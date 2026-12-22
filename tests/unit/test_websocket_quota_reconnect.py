from __future__ import annotations

import asyncio
import json
from collections import deque
from unittest.mock import AsyncMock

import anyio
import pytest

import app.modules.proxy.service as service
from app.modules.proxy._service.websocket.helpers import (
    _record_websocket_continuity_completion,
    _retire_websocket_continuity_anchor,
)
from app.modules.proxy._service.websocket.quota_reconnect import (
    completed_lite_history,
    empty_prewarm_anchor,
    native_lite_reconnect_allowed,
    record_quota_rejection,
)
from tests.fixtures.native_lite import native_lite_turn
from tests.unit.test_proxy_utils import (
    _accepted_lifecycle_request_state,
    _make_account,
    _make_api_key_data,
    _repo_factory,
    _RequestLogsRecorder,
)

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "change",
    [
        {"generate": True},
        {"input": "text"},
        {"instructions": "Retain this"},
        {"tools": []},
        {"previous_response_id": "resp_hidden"},
        {"conversation": "conv"},
        {"prompt": {"id": "prompt"}},
        {"unknown_context": "opaque"},
    ],
)
def test_empty_prewarm_needs_an_empty_request_and_terminal(change):
    payload = {"generate": False, "instructions": "", "input": []}
    request = _accepted_lifecycle_request_state(generate_false_prewarm=True, request_text=json.dumps(payload))
    assert empty_prewarm_anchor(request, "warm", []) == ("warm", request.model)
    assert empty_prewarm_anchor(request, "warm", None) is None
    assert empty_prewarm_anchor(request, "warm", [{"type": "reasoning"}]) is None
    request.request_text = json.dumps({**payload, **change})
    assert empty_prewarm_anchor(request, "warm", []) is None


def test_only_soft_native_sessions_can_use_quota_reconnect():
    native = {"originator": "codex_exec"}
    assert native_lite_reconnect_allowed(native)
    assert not native_lite_reconnect_allowed({"thread-id": "thread"})
    assert not native_lite_reconnect_allowed({**native, "X-Stainless-Lang": "python"})
    assert not native_lite_reconnect_allowed({**native, "X-Codex-Turn-State": "pinned"})


@pytest.mark.parametrize(
    "blocked",
    ["file", "turn", "capability", "injected", "concurrent", "wrong_account", "other_model", "retired", "replaced"],
)
def test_rejection_is_bound_to_one_completion_and_its_owner(blocked):
    body = native_lite_turn()
    state = service._WebSocketContinuityState()
    control = service._WebSocketUpstreamControl()
    request = _accepted_lifecycle_request_state(
        model=body["model"],
        responses_lite_model=body["model"],
        lite_client_input=(4, "prefix"),
        request_text=json.dumps(body),
        preferred_account_id="owner",
    )
    answer = [body["input"][-2]]
    state.lite_history = completed_lite_history(state, request, control, answer)
    assert state.lite_history is not None
    assert "Answer" not in repr(state.lite_history)
    state.last_completed_connection_id = control.connection_id
    _record_websocket_continuity_completion(state, request_state=request, response_id="prior", output=answer)
    request.previous_response_id = "prior"
    request.lite_client_input = (1, "delta")
    if blocked == "file":
        request.file_required_preferred_account = True
    if blocked == "turn":
        request.turn_state_owner_account_id = "owner"
    if blocked == "capability":
        request.require_security_work_authorized = True
    if blocked == "injected":
        request.proxy_injected_previous_response_id = True
    if blocked == "concurrent":
        state.last_completed_response_id = "newer"
    if blocked == "wrong_account":
        request.preferred_account_id = "other"
    if blocked == "other_model":
        request.responses_lite_model = "other"
    record_quota_rejection(
        state, request, connection_id=control.connection_id, account_id="owner", code="usage_limit_reached"
    )
    if blocked in {"retired", "replaced"}:
        assert state.quota_rejection is not None
        if blocked == "retired":
            _retire_websocket_continuity_anchor(state)
            assert state.lite_history is None
        else:
            _record_websocket_continuity_completion(state, request_state=request, response_id="newer", output=answer)
    assert state.quota_rejection is None


@pytest.mark.asyncio
@pytest.mark.parametrize("committed", [True, False])
async def test_rejected_delta_defers_owner_penalty_until_usage_settles(monkeypatch, committed):
    proxy = service.ProxyService(_repo_factory(_RequestLogsRecorder()))
    account = _make_account("owner_quota")
    key = _make_api_key_data("key_quota")
    reservation = service.ApiKeyUsageReservationData(reservation_id="r_quota", key_id=key.id, model="gpt-5.6-sol")
    request = _accepted_lifecycle_request_state(
        awaiting_response_created=True,
        response_id=None,
        response_event_count=0,
        api_key=key,
        api_key_reservation=reservation,
        response_create_gate_acquired=True,
        previous_response_id="resp_owner",
        preferred_account_id=account.id,
    )
    calls = []

    async def settle(*args, **kwargs):
        assert kwargs["wait_for_settlement"]
        calls.append("settle")
        return committed

    async def penalty(owner, error, code, **kwargs):
        assert owner.id == account.id
        calls.append(code)

    monkeypatch.setattr(proxy, "_settle_stream_api_key_usage", settle)
    monkeypatch.setattr(proxy, "_handle_stream_error", penalty)
    monkeypatch.setattr(proxy, "_write_request_log", AsyncMock())
    upstream = service._WebSocketUpstreamControl()
    pending = deque([request])
    event = {"type": "error", "status": 429, "error": {"code": "usage_limit_reached", "message": "Quota"}}
    result = await proxy._process_upstream_websocket_text(
        json.dumps(event),
        account=account,
        account_id_value=account.id,
        pending_requests=pending,
        pending_lock=anyio.Lock(),
        api_key=key,
        upstream_control=upstream,
        response_create_gate=asyncio.Semaphore(0),
    )
    assert json.loads(result)["response"]["error"]["code"] == "upstream_unavailable"
    assert not pending and upstream.replay_request_state is None
    assert calls == (["settle", "usage_limit_reached"] if committed else ["settle"])
