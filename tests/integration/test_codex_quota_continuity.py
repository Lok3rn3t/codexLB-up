"""Exercise native Codex continuations through the actual HTTP session bridge."""

from __future__ import annotations

import asyncio
import json
import time
from copy import deepcopy
from itertools import count
from threading import Barrier

import pytest
from sqlalchemy import update

from app.db.models import Account, AccountStatus
from app.modules.api_keys.repository import ApiKeysRepository
from app.modules.api_keys.service import ApiKeyCreateData, ApiKeysService
from app.modules.proxy.account_cache import get_account_selection_cache
from app.modules.usage.repository import UsageRepository
from tests.fixtures.native_lite import native_lite_code_mode_turn
from tests.integration import test_http_responses_bridge as bridge

pytestmark = pytest.mark.integration
_PATH = "/backend-api/codex/responses"
_TURN_ID = "01999999-1234-7777-9999-123456789012"


def _native_history():
    body = native_lite_code_mode_turn()
    body["model"] = "gpt-5.1"
    body["prompt_cache_key"] = "native-quota-recovery"
    body["input"].insert(3, {**body["input"][1], "id": "msg_d3", "content": [{"type": "input_text", "text": "Rules"}]})
    for index, item in enumerate(body["input"]):
        if item.get("role") == "developer":
            item["id"] = ("at_" if index == 0 else "msg_") + f"01999999-1234-7777-9999-{index:012}"
    body["input"][-1]["content"] = [{"type": "input_text", "text": "Question two"}]
    return body


def _all_turns_history():
    return {
        "model": "gpt-5.1",
        "instructions": "Return OK",
        "stream": True,
        "prompt_cache_key": "native-quota-recovery",
        "reasoning": {"context": "all_turns", "effort": "high"},
        "client_metadata": {"parent_turn_id": _TURN_ID},
        "input": [
            {"type": "configuration_update", "reasoning": {"effort": "high"}},
            {
                "role": "user",
                "content": [{"type": "input_text", "text": "Question one"}],
                "internal_chat_message_metadata_passthrough": {
                    "turn_id": _TURN_ID,
                    "content_item_metadata": [{"provenance": {"type": "harness", "hook": False}}],
                },
            },
        ],
    }


def _headers(body):
    metadata = body["client_metadata"]
    return {
        "session_id": metadata.get("session_id", "session-quota"),
        "thread-id": metadata.get("thread_id", "thread-quota"),
        "originator": "codex_cli_rs",
        "user-agent": "codex-tui/0.180.0",
    }


class _QuotaOnSecondTurn(bridge._FakeBridgeUpstreamWebSocket):
    reset_at: int
    error_code = "usage_limit_reached"
    error_message = "Usage limit reached"
    visible = False
    reject_first = False
    calls: list[dict] | None = None
    incomplete_lifecycle = False

    async def send_text(self, text: str) -> None:
        if not self.sent_text and not self.reject_first:
            await super().send_text(text)
            if self.calls:
                created = self._messages.get_nowait()
                completed_text = self._messages.get_nowait().text
                assert completed_text is not None
                completed = json.loads(completed_text)
                await self._messages.put(created)
                completed["response"]["output"] = self.calls
                for index, call in enumerate(self.calls):
                    for phase in ("added", "done"):
                        if self.incomplete_lifecycle and phase == "added":
                            continue
                        event = {
                            "type": "response.output_item." + phase,
                            "response_id": "resp_first_1",
                            "output_index": index,
                            "item": call,
                        }
                        await self._messages.put(bridge._FakeUpstreamMessage("text", text=json.dumps(event)))
                await self._messages.put(bridge._FakeUpstreamMessage("text", text=json.dumps(completed)))
            return
        self.sent_text.append(text)
        if self.visible:
            for event in (
                {"type": "response.created", "response": {"id": "resp_partial", "status": "in_progress"}},
                {"type": "response.output_text.delta", "response_id": "resp_partial", "delta": "partial"},
            ):
                await self._messages.put(bridge._FakeUpstreamMessage("text", text=json.dumps(event)))
        await self._messages.put(
            bridge._FakeUpstreamMessage(
                "text",
                text=json.dumps(
                    {
                        "type": "error",
                        "status": 429,
                        "error": {
                            "type": "rate_limit_error",
                            "code": self.error_code,
                            "message": self.error_message,
                            "resets_at": self.reset_at,
                        },
                    }
                ),
            )
        )


async def _exhaust(account_id, reset_at):
    async with bridge.SessionLocal() as db:
        await db.execute(
            update(Account)
            .where(Account.id == account_id)
            .values(status=AccountStatus.QUOTA_EXCEEDED, reset_at=reset_at)
        )
        await UsageRepository(db).add_entry(account_id, 100, window="primary", window_minutes=300, reset_at=reset_at)
    get_account_selection_cache().invalidate(propagate=False)


async def _prepare_turn(
    async_client, app_instance, monkeypatch, *, lite, live, enabled=True, peer_reset=0, tools=None, second_limit=False
):
    settings = bridge._make_dashboard_settings()
    settings.sticky_threads_enabled = True
    settings.deterministic_failover_enabled = enabled
    bridge._install_proxy_settings(
        monkeypatch, app_settings=bridge._make_app_settings(enabled=True), dashboard_settings=settings
    )
    owner_id = await bridge._import_account(async_client, "acc_native_owner", "owner@example.invalid")
    owner = await bridge._get_account(owner_id)
    upstream = _QuotaOnSecondTurn("resp_first")
    upstream.reset_at = int(time.time()) + 3600
    if tools:
        upstream.incomplete_lifecycle = tools == "incomplete"
        upstream.calls = [
            {
                "type": "function_call",
                "id": "fc_" + name,
                "name": "echo",
                "arguments": "{}",
                "call_id": name,
                "status": "completed",
            }
            for name in ("call_1", "call_2")
        ]
    if second_limit:
        peer = _QuotaOnSecondTurn("resp_peer")
        peer.reset_at = upstream.reset_at + 300
    else:
        peer = bridge._FakeBridgeUpstreamWebSocket("resp_peer")

    async def connect(headers, access_token, account_id_header, **kwargs):
        return upstream if account_id_header == owner.chatgpt_account_id else peer

    async def keep_account(self, account, **kwargs):
        return account

    monkeypatch.setattr(bridge.proxy_module, "connect_responses_websocket", connect)
    monkeypatch.setattr(bridge.proxy_module.ProxyService, "_ensure_fresh_with_budget", keep_account)
    initial = _native_history() if lite else _all_turns_history()
    headers = _headers(initial)
    first, _ = await bridge._collect_sse_events_with_headers(async_client, _PATH, headers=headers, json_body=initial)
    completed = first[-1]["response"]
    assert completed["id"] == "resp_first_1"
    if peer_reset is not None:
        peer_id = await bridge._import_account(async_client, "acc_native_peer", "peer@example.invalid")
        if peer_reset:
            await _exhaust(peer_id, upstream.reset_at + peer_reset)
    service = bridge.get_proxy_service_for_app(app_instance)
    if not live:
        await _exhaust(owner_id, upstream.reset_at)
        for session in list(service._http_bridge_sessions.values()):
            await service._close_http_bridge_session(session)
    follow = deepcopy(initial)
    if lite:
        follow["client_metadata"]["turn_id"] = _TURN_ID
    if tools:
        follow["input"].extend(completed["output"])
        follow["input"].extend(
            {"type": "function_call_output", "call_id": name, "output": "result for " + name}
            for name in ("call_1", "call_2")
        )
        return headers, follow, upstream, peer
    answer = completed["output"][0]
    answer["content"][0].update(annotations=[], logprobs=[])
    follow["input"].extend(
        [answer, {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Question three"}]}]
    )
    return headers, follow, upstream, peer


@pytest.mark.asyncio
@pytest.mark.parametrize("live", [False, True])
@pytest.mark.parametrize("case", ["complete", "incomplete", "missing", "edited", "duplicate", "reordered", "orphan"])
async def test_native_bridge_exact_tool_settlement(async_client, app_instance, monkeypatch, case, live):
    headers, body, upstream, peer = await _prepare_turn(
        async_client, app_instance, monkeypatch, lite=True, live=live, tools=case
    )
    items = body["input"]
    if case == "missing":
        items.pop()
    elif case == "edited":
        items[-4]["arguments"] = '{"changed":true}'
    elif case == "duplicate":
        items.append(items[-1])
    elif case == "reordered":
        items[-2:] = reversed(items[-2:])
    elif case == "orphan":
        items[-1]["call_id"] = "not_returned"
    response = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=body), timeout=10)
    if case != "complete":
        assert not peer.sent_text
        assert response.status_code == 400, response.text
        return
    assert response.status_code == 200 and "resp_peer_1" in response.text, response.text
    assert len(upstream.sent_text) == (2 if live else 1)
    assert len(peer.sent_text) == 1
    request = json.loads(peer.sent_text[0])
    assert "previous_response_id" not in request
    assert request["input"][-4:] == [{k: v for k, v in item.items() if k != "id"} for item in items[-4:]]
    assert peer.sent_text[0].count("result for call_1") == 1
    assert peer.sent_text[0].count("result for call_2") == 1


@pytest.mark.asyncio
@pytest.mark.parametrize("live", [True, False])
@pytest.mark.parametrize("peer_reset", [None, -1800, 1800])
async def test_native_bridge_confirmed_pool_limit(async_client, app_instance, monkeypatch, live, peer_reset):
    headers, body, upstream, peer = await _prepare_turn(
        async_client, app_instance, monkeypatch, lite=True, live=live, peer_reset=peer_reset
    )
    response = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=body), timeout=10)
    assert response.status_code == 429, response.text
    error = response.json()["error"]
    assert error["type"] == error["code"] == "usage_limit_reached"
    assert error["resets_at"] == upstream.reset_at + min(0, peer_reset or 0)
    assert not peer.sent_text
    assert len(upstream.sent_text) == (2 if live else 1)


@pytest.mark.asyncio
@pytest.mark.parametrize("offset", [-1200, 1200])
async def test_native_bridge_checks_a_warm_owner_before_dispatch(async_client, app_instance, monkeypatch, offset):
    headers, body, upstream, peer = await _prepare_turn(
        async_client, app_instance, monkeypatch, lite=True, live=True, peer_reset=offset
    )
    service = bridge.get_proxy_service_for_app(app_instance)
    session = next(iter(service._http_bridge_sessions.values()))
    await _exhaust(session.account.id, upstream.reset_at)
    for _ in range(2):
        response = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=body), timeout=10)
        assert response.status_code == 429, response.text
        assert response.json()["error"]["resets_at"] == upstream.reset_at + min(0, offset)
        assert not peer.sent_text and len(upstream.sent_text) == 1
        assert not session.pending_requests and not session.admission_waiter_count
        assert session.last_completed_response_id == "resp_first_1"


@pytest.mark.asyncio
@pytest.mark.parametrize("offset", [-1200, 1200])
@pytest.mark.parametrize("live", [True, False])
async def test_native_bridge_both_accounts_reject_live(async_client, app_instance, monkeypatch, offset, live):
    headers, body, upstream, peer = await _prepare_turn(
        async_client, app_instance, monkeypatch, lite=True, live=live, second_limit=True
    )
    peer.reject_first = True
    peer.reset_at = upstream.reset_at + offset
    response = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=body), timeout=10)
    assert len(upstream.sent_text) == (2 if live else 1) and len(peer.sent_text) == 1
    assert response.status_code == 429, response.text
    error = response.json()["error"]
    assert error["type"] == error["code"] == "usage_limit_reached"
    assert error["resets_at"] == min(upstream.reset_at, peer.reset_at)


@pytest.mark.asyncio
@pytest.mark.parametrize("case", ["disabled", "edited", "visible", "capacity"])
async def test_live_quota_never_replays_unsafe_request(async_client, app_instance, monkeypatch, case):
    headers, body, upstream, peer = await _prepare_turn(
        async_client, app_instance, monkeypatch, lite=True, live=True, enabled=case != "disabled"
    )
    if case == "edited":
        body["input"][-2]["content"][0]["text"] = "changed"
    if case == "visible":
        upstream.visible = True
    if case == "capacity":
        upstream.error_code = "server_is_overloaded"
        upstream.error_message = "The model is at capacity. Please try again later."
    response = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=body), timeout=10)
    assert len(upstream.sent_text) == 2 and not peer.sent_text
    if case in {"edited", "disabled"}:
        assert response.status_code == 400, response.text
        assert response.json()["error"]["code"] == "previous_response_owner_unavailable"
    elif case == "visible":
        assert "partial" in response.text
    else:
        assert response.status_code != 429


@pytest.mark.asyncio
@pytest.mark.parametrize("lite", [True, False], ids=["lite-tools", "all-turns"])
@pytest.mark.parametrize("live", [True, False], ids=["upstream-quota", "owner-exhausted"])
async def test_native_bridge_moves_complete_turn_once(async_client, app_instance, monkeypatch, lite, live):
    headers, follow, upstream, peer = await _prepare_turn(async_client, app_instance, monkeypatch, lite=lite, live=live)
    response = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=follow), timeout=10)
    assert response.status_code == 200, response.text
    assert "response.completed" in response.text and "response.failed" not in response.text, response.text
    assert len(upstream.sent_text) == (2 if live else 1)
    assert len(peer.sent_text) == 1
    outgoing = json.loads(peer.sent_text[0])
    assert "previous_response_id" not in outgoing
    assert outgoing["model"] == follow["model"]
    assert outgoing["input"] == [
        {k: v for k, v in item.items() if k not in {"id", "namespace"}} for item in follow["input"]
    ]
    if lite:
        assert [item.get("call_id") for item in outgoing["input"] if "call_id" in item] == [
            "call_fixture",
            "call_fixture",
            "call_wait",
            "call_wait",
        ]

    # The native client may keep sending its full, original history without
    # echoing a response ID or a synthetic HTTP turn-state header.
    another = deepcopy(follow)
    another["input"].extend(
        [
            follow["input"][-2],
            {"type": "message", "role": "user", "content": [{"type": "input_text", "text": "Next turn"}]},
        ]
    )
    third = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=another), timeout=10)
    assert third.status_code == 200 and "resp_peer_2" in third.text, third.text
    assert len(upstream.sent_text) == (2 if live else 1)
    assert len(peer.sent_text) == 2
    final = json.loads(peer.sent_text[1])
    assert final.get("previous_response_id") in (None, "resp_peer_1")
    assert peer.sent_text[1].count("Next turn") == 1
    if "previous_response_id" not in final:
        assert final["input"][: len(outgoing["input"])] == outgoing["input"]
    else:
        assert final["input"] == another["input"][-1:]


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "case",
    [
        "disabled",
        "edited",
        "wrong_answer",
        "missing_answer",
        "opaque",
        "foreign_metadata",
        "delta",
        "other_session",
        "foreign_turn_state",
        "untrusted_developer",
        "wrong_model",
        "missing_proof",
    ],
)
async def test_native_bridge_refuses_unproven_history(async_client, app_instance, monkeypatch, case):
    headers, body, upstream, peer = await _prepare_turn(
        async_client, app_instance, monkeypatch, lite=True, live=False, enabled=case != "disabled"
    )
    body["previous_response_id"] = "resp_first_1"
    if case == "edited":
        body["input"][1]["content"][0]["text"] = "edited instruction"
    elif case == "wrong_answer":
        body["input"][-2]["content"][0]["text"] = "another answer"
    elif case == "missing_answer":
        body["input"].pop(-2)
    elif case == "opaque":
        body["input"].insert(-1, {"type": "compaction", "encrypted_content": "opaque"})
    elif case == "foreign_metadata":
        body["input"][-1]["internal_chat_message_metadata_passthrough"] = {
            "turn_id": _TURN_ID,
            "content_item_metadata": [{"provenance": {"type": "harness", "file_id": "file_x"}}],
        }
    elif case == "delta":
        body["input"] = body["input"][-1:]
    elif case == "other_session":
        headers["session_id"] = body["client_metadata"]["session_id"] = _TURN_ID
    elif case == "foreign_turn_state":
        headers["x-codex-turn-state"] = "original-provider-only"
    elif case == "untrusted_developer":
        body["input"].append({**body["input"][1], "id": "msg_server_owned"})
    elif case == "wrong_model":
        body["model"] = "gpt-5.2"
    elif case == "missing_proof":
        bridge.get_proxy_service_for_app(app_instance)._codex_bridge_history._entries.clear()
    response = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=body), timeout=10)
    assert response.status_code == 400, response.text
    error = response.json()["error"]
    assert error["type"] == "invalid_request_error" and error["code"] == "previous_response_owner_unavailable"
    assert "full" in error["message"].lower() and "original account" in error["message"].lower()
    assert not peer.sent_text
    assert len(upstream.sent_text) == 1


@pytest.mark.asyncio
async def test_a_new_full_turn_can_recover_after_an_incomplete_request(async_client, app_instance, monkeypatch):
    headers, body, upstream, peer = await _prepare_turn(async_client, app_instance, monkeypatch, lite=True, live=False)
    delta = {**body, "input": body["input"][-1:], "previous_response_id": "resp_first_1"}
    for _ in range(2):
        refusal = await async_client.post(_PATH, headers=headers, json=delta)
        assert refusal.status_code == 400
    assert not peer.sent_text
    body["input"][-2]["content"][0]["logprobs"] = None
    result = await async_client.post(_PATH, headers=headers, json=body)
    assert result.status_code == 200 and "resp_peer_1" in result.text, result.text
    assert len(peer.sent_text) == len(upstream.sent_text) == 1


@pytest.mark.asyncio
async def test_native_bridge_preserves_later_turns_across_a_second_owner_change(
    async_client, app_instance, monkeypatch
):
    headers, body, owner, peer = await _prepare_turn(
        async_client, app_instance, monkeypatch, lite=True, live=False, second_limit=True
    )
    result = await async_client.post(_PATH, headers=headers, json=body)
    assert "resp_peer_1" in result.text
    third_id = await bridge._import_account(async_client, "acc_native_last", "last@example.invalid")
    third = await bridge._get_account(third_id)
    last = bridge._FakeBridgeUpstreamWebSocket("resp_last")

    async def connect(headers, access_token, account_id_header, **kwargs):
        assert account_id_header == third.chatgpt_account_id
        return last

    monkeypatch.setattr(bridge.proxy_module, "connect_responses_websocket", connect)
    for number in (1, 2):
        fresh_message = {
            "type": "message",
            "role": "user",
            "content": [{"type": "input_text", "text": f"follow {number}"}],
        }
        body["input"].extend([body["input"][-2], fresh_message])
        response = await asyncio.wait_for(async_client.post(_PATH, headers=headers, json=body), timeout=10)
        assert response.status_code == 200 and f"resp_last_{number}" in response.text, response.text
    assert len(owner.sent_text) == 1 and len(peer.sent_text) == 2 and len(last.sent_text) == 2
    assert "previous_response_id" not in json.loads(last.sent_text[0])
    assert last.sent_text[0].count("follow 1") == last.sent_text[0].count("Question three") == 1
    assert json.loads(last.sent_text[1])["previous_response_id"] == "resp_last_1"
    assert json.loads(last.sent_text[1])["input"] == body["input"][-1:]


def _synchronize_first_proxy_reads(app, monkeypatch):
    # Hold both cold reads until each dependency worker has seen an empty slot.
    state_type = type(app.state)
    original = state_type.__getattr__
    reads = count()
    gate = Barrier(2, timeout=10)

    def read(state, name):
        try:
            return original(state, name)
        except AttributeError:
            if state is app.state and name == "proxy_service" and next(reads) < 2:
                gate.wait()
            raise

    monkeypatch.setattr(state_type, "__getattr__", read)


@pytest.mark.asyncio
@pytest.mark.parametrize("live", [False, True])
async def test_concurrent_first_turns_retain_separate_key_history(async_client, app_instance, monkeypatch, live):
    settings = bridge._make_dashboard_settings()
    settings.sticky_threads_enabled = True
    settings.deterministic_failover_enabled = True
    settings.api_key_auth_enabled = True
    monkeypatch.setattr("app.core.auth.dependencies.get_settings_cache", lambda: bridge._SettingsCache(settings))
    bridge._install_proxy_settings(
        monkeypatch, app_settings=bridge._make_app_settings(enabled=True), dashboard_settings=settings
    )
    owner_id = await bridge._import_account(async_client, "cold_owner", "owner@example.invalid")
    owner = await bridge._get_account(owner_id)
    owners, peers = [], []
    reset = int(time.time()) + 3600

    async def connect(headers, access_token, account_id_header, **kwargs):
        if account_id_header == owner.chatgpt_account_id:
            socket = _QuotaOnSecondTurn(f"resp_owner_{len(owners)}")
            socket.reset_at = reset
            owners.append(socket)
            return socket
        peer = bridge._FakeBridgeUpstreamWebSocket(f"resp_peer_{len(peers)}")
        peers.append(peer)
        return peer

    async def keep_account(self, account, **kwargs):
        return account

    monkeypatch.setattr(bridge.proxy_module, "connect_responses_websocket", connect)
    monkeypatch.setattr(bridge.proxy_module.ProxyService, "_ensure_fresh_with_budget", keep_account)
    turns = []
    for label in ("alpha", "beta"):
        async with bridge.SessionLocal() as db:
            key = await ApiKeysService(ApiKeysRepository(db)).create_key(
                ApiKeyCreateData(name=label, allowed_models=["gpt-5.1"])
            )
        body = _native_history()
        body["input"][-1]["content"][0]["text"] = f"Question from {label}"
        result = next(item for item in body["input"] if item["type"] == "function_call_output")
        result["output"][0]["text"] = f"Result for {label}"
        turns.append(({**_headers(body), "authorization": f"Bearer {key.key}"}, body))

    async def start(headers, body):
        events, _ = await bridge._collect_sse_events_with_headers(async_client, _PATH, headers=headers, json_body=body)
        assert events[-1]["type"] == "response.completed"
        body["client_metadata"]["turn_id"] = _TURN_ID
        body["input"].extend(events[-1]["response"]["output"])
        body["input"].append({"role": "user", "type": "message", "content": [{"type": "input_text", "text": "Next"}]})

    with monkeypatch.context() as cold_start:
        _synchronize_first_proxy_reads(app_instance, cold_start)
        async with asyncio.TaskGroup() as group:
            for headers, body in turns:
                group.create_task(start(headers, body))
    assert len(owners) == 2
    await bridge._import_account(async_client, "cold_peer", "peer@example.invalid")
    if not live:
        await _exhaust(owner_id, reset)
        service = bridge.get_proxy_service_for_app(app_instance)
        for session in list(service._http_bridge_sessions.values()):
            await service._close_http_bridge_session(session)

    for headers, body in reversed(turns):
        response = await async_client.post(_PATH, headers=headers, json=body)
        assert response.status_code == 200 and "response.completed" in response.text, response.text
        assert peers and f"{peers[-1].response_id_prefix}_1" in response.text
        sent = json.loads(peers[-1].sent_text[0])
        assert "previous_response_id" not in sent
        assert sent["input"] == [
            {k: v for k, v in item.items() if k not in {"id", "namespace"}} for item in body["input"]
        ]
    assert len(peers) == 2 and all(len(peer.sent_text) == 1 for peer in peers)
