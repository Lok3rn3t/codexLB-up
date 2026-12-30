"""A fresh client request can prove history that a rejected delta did not carry."""

from __future__ import annotations

import asyncio
import json
import time
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.testclient import TestClient

import app.modules.proxy.api as proxy_api
import app.modules.proxy.service as proxy_service
from app.modules.proxy.account_cache import clear_account_routing_unavailable
from tests.fixtures.native_lite import native_lite_turn
from tests.integration.test_proxy_websocket_responses import (
    _FakeUpstreamMessage,
    _seed_quota_ws_owner,
    _SequencedUpstreamWebSocket,
    _websocket_settings,
)

pytestmark = pytest.mark.integration


def _message(value):
    return _FakeUpstreamMessage("text", text=json.dumps(value))


def _completion(response_id, output):
    usage = {"input_tokens": 8, "output_tokens": int(bool(output)), "total_tokens": 8 + int(bool(output))}
    return [
        _message({"type": "response.created", "response": {"id": response_id, "status": "in_progress"}}),
        _message(
            {
                "type": "response.completed",
                "response": {"id": response_id, "status": "completed", "output": output, "usage": usage},
            }
        ),
    ]


def _complete(websocket, data):
    websocket.send_json(data)
    assert websocket.receive_json()["type"] == "response.created"
    assert websocket.receive_json()["type"] == "response.completed"


@pytest.mark.parametrize(
    "mode",
    [
        "empty_prewarm",
        "no_prewarm",
        "third_turn",
        "bad_timing",
        "sdk",
        "wrong_model",
        "other_prewarm",
        "missing_output",
        "context_prewarm",
        "changed_output",
        "changed_delta",
        "other_turn",
        "unknown_metadata",
        "disabled",
        "single_account",
        "other_failure",
        "both_owner_first",
        "both_peer_first",
        "owner_alone",
        "explicit_anchor",
    ],
)
def test_quota_reconnect_requires_the_complete_native_turn(app_instance, monkeypatch, mode):
    data = native_lite_turn()
    data["type"] = "response.create"
    metadata = data["client_metadata"]
    metadata["ws_request_header_x_openai_internal_codex_responses_lite"] = "true"
    metadata["x-codex-ws-stream-request-start-ms"] = "1700000000000"
    headers = {
        "thread-id": metadata["thread_id"],
        "session-id": metadata["session_id"],
        "originator": "codex_exec",
        "x-codex-turn-metadata": json.dumps({"request_kind": "prewarm"}),
    }
    answer = data["input"][-2]
    quota = "server_is_overloaded" if mode == "other_failure" else "usage_limit_reached"
    reset = int(time.time()) + 3600
    peer_reset = reset + (-900 if mode == "both_peer_first" else 900)
    if mode.startswith("both_") or mode == "owner_alone":
        asyncio.run(_seed_quota_ws_owner("owner_lite"))
        if mode != "owner_alone":
            asyncio.run(_seed_quota_ws_owner("replacement_lite"))

    def refusal(deadline):
        error = {"code": quota, "type": "rate_limit_error", "message": "Unavailable", "resets_at": deadline}
        return [_message({"type": "error", "status": 429, "error": error})]

    batches = [
        _completion("resp_first", [answer]),
        refusal(reset),
    ]
    middle = {**data["input"][3], "id": "msg_middle", "content": [{"type": "input_text", "text": "Middle"}]}
    middle_answer = {**answer, "id": "msg_middle_answer"}
    if mode == "third_turn":
        batches.insert(1, _completion("resp_middle", [middle_answer]))
    if mode != "no_prewarm":
        batches.insert(0, _completion("resp_warm", []))
    first = _SequencedUpstreamWebSocket([], deferred_message_batches=batches)
    peer_batch = refusal(peer_reset) if mode.startswith("both_") else _completion("resp_final", [])
    second = _SequencedUpstreamWebSocket([], deferred_message_batches=[peer_batch])
    connections = []
    reallocations = []

    async def connect(self, headers, *, request_state, **kwargs):
        reallocations.append(kwargs["reallocate_sticky"])
        connections.append((request_state.preferred_account_id, set(request_state.excluded_account_ids)))
        if len(connections) == 1:
            return SimpleNamespace(id="owner_lite"), first
        assert len(connections) == 2, "a confirmed pool limit must stop reconnects"
        account = request_state.preferred_account_id or "replacement_lite"
        return SimpleNamespace(id=account), second

    settings = _websocket_settings(
        deterministic_failover_enabled=mode != "disabled",
        routing_strategy="single_account" if mode == "single_account" else "usage_weighted",
    )
    monkeypatch.setattr(proxy_api, "_websocket_firewall_denial_response", AsyncMock(return_value=None))
    monkeypatch.setattr(proxy_api, "validate_proxy_api_key_authorization", AsyncMock(return_value=None))
    monkeypatch.setattr(
        proxy_service, "get_settings_cache", lambda: SimpleNamespace(get=AsyncMock(return_value=settings))
    )
    service = proxy_service.ProxyService
    monkeypatch.setattr(service, "_connect_proxy_websocket", connect)
    monkeypatch.setattr(service, "_resolve_websocket_previous_response_owner", AsyncMock(return_value="owner_lite"))
    health = AsyncMock()
    monkeypatch.setattr(service, "_handle_stream_error", health)
    monkeypatch.setattr(service, "_write_request_log", AsyncMock())

    with TestClient(app_instance) as client:
        for account in ("owner_lite", "replacement_lite"):
            clear_account_routing_unavailable(account)
        path = "/backend-api/codex/responses"
        with client.websocket_connect(path, headers=headers) as websocket:
            initial = {**data, "input": data["input"][:-2]}
            if mode != "no_prewarm":
                warm = {"type": "response.create", "model": data["model"], "instructions": "", "generate": False}
                _complete(websocket, {**warm, "input": data["input"][:1] if mode == "context_prewarm" else []})
                initial["previous_response_id"] = "resp_other" if mode == "other_prewarm" else "resp_warm"
            _complete(websocket, initial)
            previous = "resp_first"
            if mode == "third_turn":
                _complete(websocket, {**data, "previous_response_id": previous, "input": [middle]})
                previous = "resp_middle"
                data["input"][-1:-1] = [middle, middle_answer]
            websocket.send_json({**data, "previous_response_id": previous, "input": data["input"][-1:]})
            rejected = websocket.receive_json()
            if mode == "owner_alone":
                assert rejected["type"] == "error" and rejected["status"] == 429
                error = rejected["error"]
                assert error["code"] == error["type"] == "usage_limit_reached"
                assert error["resets_at"] == reset
                assert len(connections) == 1 and not second.sent_text
                return
            assert rejected["type"] == "response.failed"
            assert rejected["response"]["error"]["code"] == "upstream_unavailable"
            assert len(connections) == 1
            assert second.sent_text == []
            delta = json.loads(first.sent_text[-1])
            assert delta["previous_response_id"] == previous
            assert len(delta["input"]) == 1

        metadata["x-codex-ws-stream-request-start-ms"] = "1700000000001"
        if mode == "bad_timing":
            metadata["x-codex-ws-stream-request-start-ms"] = "invalid"
        if mode == "sdk":
            headers["x-stainless-lang"] = "python"
        if mode == "wrong_model":
            data["model"] = "gpt-5.4"
        if mode == "missing_output":
            data["input"].pop(-2)
        if mode == "changed_output":
            data["input"][-2]["content"][0]["text"] = "Changed"
        if mode == "changed_delta":
            data["input"][-1]["content"][0]["text"] = "Another question"
        if mode == "other_turn":
            metadata["turn_id"] = metadata["session_id"]
        if mode == "unknown_metadata":
            metadata["unknown"] = "unverified"
        if mode == "explicit_anchor":
            data["previous_response_id"] = "resp_first"
        with client.websocket_connect(path, headers=headers) as websocket:
            if mode.startswith("both_"):
                websocket.send_json(data)
                failed = websocket.receive_json()
                assert failed["type"] == "error" and failed["status"] == 429, failed
                error = failed["error"]
                assert error["code"] == error["type"] == "usage_limit_reached"
                assert error["resets_at"] == min(reset, peer_reset)
                penalties = health.await_args_list
                assert [(args[0].id, args[1].get("resets_at")) for args, _ in penalties] == [
                    ("owner_lite", reset),
                    ("replacement_lite", peer_reset),
                ]
            else:
                _complete(websocket, data)

    assert len(connections) == 2 and len(second.sent_text) == 1
    body = json.loads(second.sent_text[0])
    if mode in {"empty_prewarm", "no_prewarm", "third_turn"} or mode.startswith("both_"):
        assert reallocations == [False, True]
        assert connections[1] == (None, {"owner_lite"})
        assert "previous_response_id" not in body
        assert body["input"] == [{key: value for key, value in item.items() if key != "id"} for item in data["input"]]
        assert body["reasoning"] == data["reasoning"]
        assert body["client_metadata"]["x-codex-ws-stream-request-start-ms"] == "1700000000001"
    else:
        assert reallocations == [False, False]
        assert connections[1] == ("owner_lite", set())
        assert body["previous_response_id"] == "resp_first"
