from __future__ import annotations

import asyncio
import json
from collections.abc import Iterator
from dataclasses import dataclass, field

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

import app.modules.proxy.service as proxy_module
from app.core.clients.proxy_websocket import UpstreamWebSocketMessage
from app.core.config.settings import get_settings
from app.core.crypto import TokenEncryptor
from app.core.openai.model_registry import get_model_registry, parse_upstream_model
from app.core.openai.requests import ResponsesRequest
from app.core.types import JsonValue
from app.core.utils.time import utcnow
from app.db.models import Account, AccountStatus
from app.db.session import SessionLocal
from app.modules.api_keys.repository import ApiKeysRepository
from app.modules.api_keys.service import ApiKeyCreateData, ApiKeysService
from app.modules.proxy.http_bridge_forwarding import HTTPBridgeForwardContext, build_owner_forward_headers

pytestmark = pytest.mark.integration

_ACCOUNTS = ("tier-a", "tier-b")
_MODEL = "gpt-6.3-astra"
_WS_URL = "ws://localhost/backend-api/codex/responses"
_CREATE = {"type": "response.create", "model": _MODEL, "input": "first turn"}


async def _seed_accounts() -> str:
    encryptor = TokenEncryptor()
    async with SessionLocal() as session:
        for account_id in _ACCOUNTS:
            session.add(
                Account(
                    id=account_id,
                    chatgpt_account_id=account_id,
                    email=f"{account_id}@example.invalid",
                    plan_type="plus",
                    access_token_encrypted=encryptor.encrypt("access"),
                    refresh_token_encrypted=encryptor.encrypt("refresh"),
                    id_token_encrypted=encryptor.encrypt("id"),
                    last_refresh=utcnow(),
                    status=AccountStatus.ACTIVE,
                )
            )
        await session.commit()
        key = await ApiKeysService(ApiKeysRepository(session)).create_key(
            ApiKeyCreateData(name="tier-test", allowed_models=None, transport_policy_override="always_websocket")
        )
        return key.key


async def _publish_catalog(standard_only: tuple[str, ...] = (), model: str = _MODEL) -> None:
    tiers: list[JsonValue] = [{"id": "priority"}]
    if model == "gpt-6.2-sol":
        tiers.append({"id": "ultrafast"})
    fast = parse_upstream_model(
        {
            "slug": model,
            "service_tiers": tiers,
            "multi_agent_reasoning_effort": "xhigh",
            "supported_reasoning_levels": [
                {"effort": effort, "description": effort}
                for effort in ("low", "high", "xhigh", "max", "ultra", "persistent")
            ],
        }
    )
    regular = parse_upstream_model({"slug": model, "service_tiers": [{"id": "default"}]})
    await get_model_registry().update(
        {"plus": [regular if standard_only == _ACCOUNTS else fast]},
        per_account_results={key: ("plus", [regular if key in standard_only else fast]) for key in _ACCOUNTS},
        active_account_plans=dict.fromkeys(_ACCOUNTS, "plus"),
    )


@dataclass
class _Upstream:
    account_id: str
    headers: dict[str, str]
    overload: bool
    hold: bool
    report_default: bool
    frames: list[dict[str, JsonValue]] = field(default_factory=list)
    events: asyncio.Queue[UpstreamWebSocketMessage] = field(default_factory=asyncio.Queue)
    closed: bool = False
    response_id: str = ""

    def response_header(self, name: str) -> str | None:
        return f"turn-{self.account_id}" if name == "x-codex-turn-state" else None

    def emit(self, kind: str, **fields: object) -> None:
        self.events.put_nowait(UpstreamWebSocketMessage(kind="text", text=json.dumps({"type": kind, **fields})))

    async def send_text(self, text: str) -> None:
        frame = json.loads(text)
        self.frames.append(frame)
        self.response_id = f"resp_{self.account_id}_{len(self.frames)}"
        response = {"id": self.response_id, "model": frame["model"], "status": "in_progress"}
        if self.report_default:
            response["service_tier"] = "default"
        self.emit("response.created", response=response)
        if self.overload:
            self.emit("response.in_progress", response=response)
            self.emit(
                "error",
                error={
                    "type": "service_unavailable_error",
                    "code": "server_is_overloaded",
                    "message": "Our servers are currently overloaded. Please try again later.",
                },
            )
        elif not self.hold:
            self.complete()

    def complete(self) -> None:
        self.emit(
            "response.completed",
            response={
                "id": self.response_id,
                "model": self.frames[-1]["model"],
                "status": "completed",
                "output": [],
                "usage": {"input_tokens": 2, "output_tokens": 1, "total_tokens": 3},
            },
        )

    async def receive(self) -> UpstreamWebSocketMessage:
        return await self.events.get()

    def archive_received(self, message: UpstreamWebSocketMessage) -> None:
        pass

    async def close(self) -> None:
        self.closed = True


@dataclass
class _Connections:
    opened: list[_Upstream] = field(default_factory=list)
    overload_first: bool = False
    hold_first: bool = False
    replacement_reports_default: bool = False

    async def connect(self, headers: dict[str, str], access_token: str, account_id: str, **kwargs: object) -> _Upstream:
        assert account_id in _ACCOUNTS
        socket = _Upstream(
            account_id,
            headers,
            overload=self.overload_first and not self.opened,
            hold=self.hold_first and not self.opened,
            report_default=self.replacement_reports_default if self.opened else self.overload_first,
        )
        self.opened.append(socket)
        return socket


@pytest.fixture
def connections(monkeypatch: pytest.MonkeyPatch) -> _Connections:
    connections = _Connections()
    monkeypatch.setattr(proxy_module, "connect_responses_websocket", connections.connect)
    return connections


@pytest.fixture
def client(app_instance: FastAPI, monkeypatch: pytest.MonkeyPatch) -> Iterator[TestClient]:
    monkeypatch.setenv("CODEX_LB_HTTP_RESPONSES_SESSION_BRIDGE_ENABLED", "true")
    monkeypatch.setenv("CODEX_LB_HTTP_RESPONSES_SESSION_BRIDGE_CODEX_PREWARM_ENABLED", "false")
    get_settings.cache_clear()
    try:
        with TestClient(app_instance, client=("127.0.0.1", 50000)) as client:
            assert client.portal is not None
            token = client.portal.call(_seed_accounts)
            client.headers["authorization"] = f"Bearer {token}"
            yield client
    finally:
        get_settings.cache_clear()


def _effort_update(effort: str) -> dict[str, JsonValue]:
    return {"type": "configuration_update", "reasoning": {"effort": effort}}


def test_websocket_mode_updates_follow_only_the_matching_response(
    app_instance: FastAPI, client: TestClient, connections: _Connections
) -> None:
    assert client.portal is not None
    client.portal.call(_publish_catalog)
    user = {"role": "user", "content": "next"}
    baseline = {**_CREATE, "reasoning": {"effort": "high"}, "service_tier": "fast"}
    with client.websocket_connect(_WS_URL) as ws:
        response_id = None
        for index, inputs in enumerate(
            (
                [user, _effort_update("high")],
                [user, _effort_update("persistent")],
                [user],
                [user, _effort_update("disabled"), _effort_update("low")],
                [user],
            )
        ):
            frame = {**baseline, "input": inputs}
            if response_id and index != 4:
                frame["previous_response_id"] = response_id
            ws.send_json(frame)
            assert ws.receive_json()["type"] == "response.created"
            done = ws.receive_json()
            assert done["type"] == "response.completed"
            response_id = done["response"]["id"]
    [socket] = connections.opened
    assert [item["reasoning"] for item in socket.frames] == [{"effort": "high"}] * 5
    assert all(item.get("service_tier") == "priority" for item in socket.frames)
    assert isinstance(socket.frames[1]["input"], list)
    assert _effort_update("disabled") in socket.frames[1]["input"]
    assert client.portal.call(app_instance.state.proxy_service.drain_persistence_tasks, 5.0)
    logs = client.get("http://localhost/api/request-logs").json()["requests"]
    assert [(row["reasoningEffort"], row["reasoningMode"]) for row in reversed(logs)] == [
        ("high", None),
        ("disabled", "persistent"),
        ("disabled", "persistent"),
        ("low", None),
        ("high", None),
    ]


def test_websocket_persistent_deadline_rejects_conflict_then_accepts_clock(
    client: TestClient, connections: _Connections
) -> None:
    reasoning = {"experimental": {"persistent": {"deadline": "24h"}}}
    clock = [{"type": "clock"}]
    with client.websocket_connect(_WS_URL) as ws:
        ws.send_json({**_CREATE, "reasoning": {**reasoning, "effort": "high"}, "tools": clock})
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["error"]["code"] == "invalid_request_error"
        assert error["error"]["param"] == "reasoning.effort"
        assert not connections.opened
        ws.send_json({**_CREATE, "reasoning": reasoning, "tools": clock})
        assert ws.receive_json()["type"] == "response.created"
        assert ws.receive_json()["type"] == "response.completed"
    [socket] = connections.opened
    [frame] = socket.frames
    assert frame["reasoning"] == reasoning
    assert frame["tools"] == clock


def test_websocket_key_checks_each_mode_update(client: TestClient, connections: _Connections) -> None:
    key = client.post(
        "http://localhost/api/api-keys/",
        json={
            "name": "mode policy",
            "allowedReasoningEfforts": ["persistent", "high"],
        },
    ).json()
    assert client.put("http://localhost/api/settings", json={"apiKeyAuthEnabled": True}).status_code == 200
    client.headers["authorization"] = f"Bearer {key['key']}"
    baseline = {**_CREATE, "reasoning": {"effort": "high"}}
    with client.websocket_connect(_WS_URL) as ws:
        for effort in ("disabled", "max", "high"):
            ws.send_json({**baseline, "input": [_effort_update(effort), {"role": "user", "content": effort}]})
            event = ws.receive_json()
            if effort == "max":
                assert event["type"] == "error"
                assert event["error"]["code"] == "reasoning_effort_not_allowed"
            else:
                assert event["type"] == "response.created"
                assert ws.receive_json()["type"] == "response.completed"
    [socket] = connections.opened
    assert len(socket.frames) == 2
    assert isinstance(socket.frames[0]["input"], list)
    assert isinstance(socket.frames[1]["input"], list)
    assert _effort_update("disabled") in socket.frames[0]["input"]
    assert _effort_update("high") in socket.frames[1]["input"]


@pytest.mark.parametrize(("selection", "wire"), [("ultra", "xhigh"), ("persistent", "disabled")])
def test_http_bridge_preserves_mode_and_speed(
    app_instance: FastAPI, client: TestClient, connections: _Connections, selection: str, wire: str
) -> None:
    assert client.portal is not None
    client.portal.call(_publish_catalog)
    body = {
        "model": _MODEL,
        "input": "test",
        "reasoning": {"effort": selection},
        "stream": True,
        "service_tier": "fast",
        "prompt_cache_key": "modes",
    }
    response = client.post("http://localhost/v1/responses", json=body)
    assert response.status_code == 200 and "response.completed" in response.text
    [socket] = connections.opened
    [frame] = socket.frames
    assert frame["reasoning"] == {"effort": wire}
    assert frame["service_tier"] == "priority"
    assert client.portal.call(app_instance.state.proxy_service.drain_persistence_tasks, 5.0)
    [row] = client.get("http://localhost/api/request-logs").json()["requests"]
    assert (row["reasoningEffort"], row["reasoningMode"], row["requestedServiceTier"]) == (wire, selection, "priority")


@pytest.mark.parametrize(("effort", "observed"), [("disabled", "persistent"), ("xhigh", None)])
def test_bridge_owner_observes_only_signed_wire_evidence(
    app_instance: FastAPI,
    client: TestClient,
    connections: _Connections,
    effort: str,
    observed: str | None,
) -> None:
    assert client.portal is not None
    client.portal.call(_publish_catalog)
    payload = ResponsesRequest.model_validate(
        {
            "model": _MODEL,
            "input": [_effort_update(effort), {"role": "user", "content": "continue"}],
            "instructions": "hi",
            "reasoning": {"effort": "high"},
            "service_tier": "priority",
            "stream": True,
            "prompt_cache_key": "mode-owner",
        }
    )
    headers = build_owner_forward_headers(
        headers={"authorization": client.headers["authorization"]},
        payload=payload,
        context=HTTPBridgeForwardContext(
            origin_instance="origin-instance",
            target_instance=get_settings().http_responses_session_bridge_instance_id,
            codex_session_affinity=True,
            downstream_turn_state=None,
        ),
    )
    response = client.post(
        "http://localhost/internal/bridge/responses", headers=headers, json=payload.model_dump_for_forwarding()
    )
    assert response.status_code == 200 and "response.completed" in response.text
    [socket] = connections.opened
    assert socket.frames[0]["reasoning"] == {"effort": "high"}
    assert client.portal.call(app_instance.state.proxy_service.drain_persistence_tasks, 5.0)
    [row] = client.get("http://localhost/api/request-logs").json()["requests"]
    assert (row["reasoningEffort"], row["reasoningMode"]) == (effort, observed)


@pytest.mark.parametrize("block_fast", [False, True])
@pytest.mark.parametrize("block_ultrafast", [False, True])
def test_websocket_service_tier_controls_are_independent(
    client: TestClient, connections: _Connections, block_fast: bool, block_ultrafast: bool
) -> None:
    assert client.portal is not None
    client.portal.call(_publish_catalog, (), "gpt-6.2-sol")
    settings = "http://localhost/api/settings"
    assert client.put(settings, json={"prohibitFastMode": block_fast}).status_code == 200
    updated = client.put(settings, json={"prohibitUltrafastMode": block_ultrafast}).json()
    assert updated["prohibitFastMode"] is block_fast
    assert updated["prohibitUltrafastMode"] is block_ultrafast
    with client.websocket_connect(_WS_URL) as ws:
        for tier in ("ultrafast", "fast"):
            ws.send_json({**_CREATE, "model": "gpt-6.2-sol", "input": tier, "service_tier": tier})
            assert ws.receive_json()["type"] == "response.created"
            assert ws.receive_json()["type"] == "response.completed"
    [socket] = connections.opened
    ultra, fast = socket.frames
    assert ("service_tier" not in ultra) is block_ultrafast
    assert ("service_tier" not in fast) is block_fast
    assert ultra.get("service_tier") == (None if block_ultrafast else "ultrafast")
    assert fast.get("service_tier") == (None if block_fast else "priority")


@pytest.mark.parametrize("case", ["unsupported", "supported", "no_catalog", "anchored"])
def test_direct_websocket_service_tier_reuse(client: TestClient, connections: _Connections, case: str) -> None:
    assert client.portal is not None
    with client.websocket_connect(_WS_URL) as ws:
        ws.send_json(_CREATE)
        assert ws.receive_json()["type"] == "response.created"
        assert ws.receive_json()["type"] == "response.completed"
        first = connections.opened[0]
        if case != "no_catalog":
            client.portal.call(_publish_catalog, () if case == "supported" else (first.account_id,))
        follow_up = {**_CREATE, "input": "next turn", "service_tier": "fast"}
        if case == "anchored":
            follow_up["previous_response_id"] = first.response_id
        ws.send_json(follow_up)
        assert ws.receive_json()["type"] == "response.created"
        assert ws.receive_json()["type"] == "response.completed"
        if case == "unsupported":
            assert len(connections.opened) == 2
            replacement = connections.opened[1]
            assert first.closed and first.account_id != replacement.account_id
            assert "x-codex-turn-state" not in replacement.headers
        else:
            assert connections.opened == [first]
        if case == "anchored":
            assert first.frames[-1]["previous_response_id"] == follow_up["previous_response_id"]
        assert connections.opened[-1].frames[-1]["service_tier"] == "priority"


def test_websocket_service_tier_switch_preserves_pending_response(
    client: TestClient, connections: _Connections
) -> None:
    assert client.portal is not None
    connections.hold_first = True
    with client.websocket_connect(_WS_URL) as ws:
        ws.send_json(_CREATE)
        assert ws.receive_json()["type"] == "response.created"
        first = connections.opened[0]
        client.portal.call(_publish_catalog, (first.account_id,))
        follow_up = {**_CREATE, "input": "new request", "service_tier": "priority"}
        ws.send_json(follow_up)
        error = ws.receive_json()
        assert error["type"] == "response.failed"
        assert error["response"]["error"]["code"] == "stream_incomplete"
        assert not first.closed and len(first.frames) == 1
        client.portal.call(first.complete)
        assert ws.receive_json()["type"] == "response.completed"
        ws.send_json(follow_up)
        assert ws.receive_json()["type"] == "response.created"
        assert ws.receive_json()["type"] == "response.completed"
        assert first.closed and connections.opened[-1].account_id != first.account_id


def test_reserve_changes_take_effect_on_open_websocket(client: TestClient, connections: _Connections) -> None:
    with client.websocket_connect(_WS_URL) as ws:
        ws.send_json(_CREATE)
        assert ws.receive_json()["type"] == "response.created"
        assert ws.receive_json()["type"] == "response.completed"
        [owner] = connections.opened
        path = f"http://localhost/api/accounts/{owner.account_id}"
        assert client.patch(path, json={"reserveSecondaryPercent": 15}).status_code == 200
        anchored = {**_CREATE, "input": "follow up", "previous_response_id": owner.response_id}
        ws.send_json(anchored)
        event = ws.receive_json()
        assert event["type"] == "response.failed"
        assert event["response"]["error"]["code"] == "account_usage_limit_unavailable"
        assert len(owner.frames) == 1 and connections.opened == [owner]
        assert client.patch(path, json={"reserveSecondaryPercent": 0}).status_code == 200
        ws.send_json(anchored)
        assert ws.receive_json()["type"] == "response.created"
        assert ws.receive_json()["type"] == "response.completed"
        assert len(owner.frames) == 2 and connections.opened == [owner]


def test_reserve_blocks_anchored_http_bridge_before_sending(client: TestClient, connections: _Connections) -> None:
    body = {"model": _MODEL, "input": "start", "stream": True, "prompt_cache_key": "weekly"}
    url = "http://localhost/v1/responses"
    response = client.post(url, json=body)
    assert response.status_code == 200 and "response.completed" in response.text
    [owner] = connections.opened
    path = f"http://localhost/api/accounts/{owner.account_id}"
    assert client.patch(path, json={"reserveSecondaryPercent": 15}).status_code == 200
    response = client.post(url, json={**body, "input": "continue", "previous_response_id": owner.response_id})
    assert "account_usage_limit_unavailable" in response.text
    assert len(owner.frames) == 1 and connections.opened == [owner]


def test_websocket_service_tier_without_eligible_account(client: TestClient, connections: _Connections) -> None:
    assert client.portal is not None
    client.portal.call(_publish_catalog, _ACCOUNTS)
    with client.websocket_connect(_WS_URL) as ws:
        ws.send_json(_CREATE)
        assert ws.receive_json()["type"] == "response.created"
        assert ws.receive_json()["type"] == "response.completed"
        ws.send_json({**_CREATE, "input": "independent", "service_tier": "fast"})
        error = ws.receive_json()
        assert error["type"] == "error"
        assert error["error"]["code"] == "no_plan_support_for_model"
        assert "priority" in error["error"]["message"]
        assert len(connections.opened) == 1 and len(connections.opened[0].frames) == 1


@pytest.mark.parametrize("transport", ["direct", "bridge"])
@pytest.mark.parametrize("actual", [None, "default"])
def test_websocket_replay_service_tier_is_per_attempt(
    app_instance: FastAPI, client: TestClient, connections: _Connections, transport: str, actual: str | None
) -> None:
    assert client.portal is not None
    client.portal.call(_publish_catalog)
    connections.overload_first = True
    connections.replacement_reports_default = actual is not None
    body = {"model": _MODEL, "input": "retry", "service_tier": "priority", "stream": True}
    if transport == "direct":
        with client.websocket_connect(_WS_URL) as ws:
            ws.send_json({"type": "response.create", **body})
            assert ws.receive_json()["type"] == "response.created"
            assert ws.receive_json()["type"] == "response.in_progress"
            assert ws.receive_json()["type"] == "response.completed"
    else:
        response = client.post("http://localhost/v1/responses", json={**body, "prompt_cache_key": "retry"})
        assert response.status_code == 200 and "response.completed" in response.text
    first, replacement = connections.opened
    assert first.account_id != replacement.account_id
    assert first.frames[0]["service_tier"] == replacement.frames[0]["service_tier"] == "priority"
    assert client.portal.call(app_instance.state.proxy_service.drain_persistence_tasks, 5.0)
    [row] = client.get("http://localhost/api/request-logs").json()["requests"]
    assert row["status"] == "ok" and row["accountId"] == replacement.account_id
    assert row["requestedServiceTier"] == "priority"
    assert row["actualServiceTier"] == actual
    assert row["serviceTier"] == (actual or "priority")
