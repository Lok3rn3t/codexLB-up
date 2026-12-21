from __future__ import annotations

import json
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.responses import JSONResponse
from fastapi.testclient import TestClient
from starlette.testclient import WebSocketDenialResponse

from app.core.clients import proxy
from app.core.clients.proxy import CODEX_LB_REQUIRED_CAPABILITY_HEADER
from app.modules.proxy import api, service
from app.modules.proxy._service import support

pytestmark = pytest.mark.integration

_LIMIT = "x-codex-websocket-max-message-bytes"
_ROUTES = ("/backend-api/codex/responses", "/v1/responses")


@pytest.fixture
def handshake(app_instance, monkeypatch):
    settings = SimpleNamespace(upstream_stream_transport="auto")
    cache = SimpleNamespace(get=AsyncMock(return_value=settings))
    monkeypatch.setattr(api, "get_settings_cache", lambda: cache)
    monkeypatch.setattr(api, "_validate_proxy_websocket_request", AsyncMock(return_value=(None, None)))
    monkeypatch.setattr(support, "upstream_websocket_transport_recently_failed", lambda: False)
    handler = AsyncMock()
    monkeypatch.setattr(service.ProxyService, "proxy_responses_websocket", handler)
    with TestClient(app_instance) as client:
        yield client, settings, handler


@pytest.mark.parametrize("route", _ROUTES)
@pytest.mark.parametrize("server_limit", [None, 2**20, 128 * 2**20])
def test_auto_negotiates_a_server_owned_upload_budget(handshake, route, server_limit):
    client, _, handler = handshake
    if server_limit is not None:
        client.app_state["codex_lb_ws_max_size"] = server_limit
    with client.websocket_connect(route, headers={_LIMIT: "1", "x-codex-turn-state": "existing-token"}) as ws:
        headers = list(ws.extra_headers)
        assert [v for k, v in headers if k == _LIMIT.encode()] == [b"1048576" if server_limit == 2**20 else b"14680064"]
        assert dict(headers)[b"x-codex-turn-state"] == b"existing-token"
    handler.assert_awaited_once()
    assert handler.await_args.kwargs["codex_session_affinity"] == route.startswith("/backend-api/")
    assert _LIMIT not in handler.await_args.args[1]


@pytest.mark.parametrize("route", _ROUTES)
@pytest.mark.parametrize("transport,capability", [("websocket", False), ("auto", True), ("http", True)])
def test_websocket_only_routes_do_not_advertise_http_fallback(handshake, route, transport, capability):
    client, settings, handler = handshake
    settings.upstream_stream_transport = transport
    headers = {CODEX_LB_REQUIRED_CAPABILITY_HEADER: "security_work_authorized"} if capability else {}
    with client.websocket_connect(route, headers=headers) as ws:
        accepted = dict(ws.extra_headers)
        assert _LIMIT.encode() not in accepted
        assert accepted[b"x-codex-turn-state"].startswith(b"turn_")
    handler.assert_awaited_once()


@pytest.mark.parametrize("route", _ROUTES)
@pytest.mark.parametrize("denial", ["http", "outage", "forbidden"])
def test_denied_handshakes_do_not_advertise_a_size(handshake, route, denial, monkeypatch):
    client, settings, handler = handshake
    if denial == "forbidden":
        denied = JSONResponse({"error": "forbidden"}, status_code=403)
        monkeypatch.setattr(api, "_validate_proxy_websocket_request", AsyncMock(return_value=(None, denied)))
    elif denial == "outage":
        monkeypatch.setattr(support, "upstream_websocket_transport_recently_failed", lambda: True)
    else:
        settings.upstream_stream_transport = "http"

    with pytest.raises(WebSocketDenialResponse) as exc, client.websocket_connect(route):
        pytest.fail("the upgrade should be denied")
    assert exc.value.status_code == (403 if denial == "forbidden" else 426)
    assert _LIMIT not in exc.value.headers
    handler.assert_not_awaited()


def _hosted_turn():
    return [
        {"type": "computer_call", "call_id": "private-call-id", "action": {"type": "screenshot"}},
        {
            "type": "computer_call_output",
            "call_id": "private-call-id",
            "output": {"type": "computer_screenshot", "image_url": "data:image/png;base64," + "A" * 500_000},
        },
    ]


def _check_screenshot_error(error, code):
    assert error["code"] == code
    assert error["type"] == "invalid_request_error"
    assert error["param"] == "input"
    assert "computer_screenshot" in error["message"] and "new thread" in error["message"]
    assert "private-call-id" not in error["message"] and "data:image" not in error["message"]


@pytest.mark.parametrize("route", _ROUTES)
def test_legacy_upload_identifies_hosted_screenshots_before_connect(app_instance, monkeypatch, tmp_path, route):
    monkeypatch.setattr(api, "_validate_proxy_websocket_request", AsyncMock(return_value=(None, None)))
    monkeypatch.setattr(service, "_UPSTREAM_RESPONSE_CREATE_MAX_BYTES", 2048)
    monkeypatch.setattr(service, "_OVERSIZED_RESPONSE_CREATE_DUMP_DIR", tmp_path)
    connect = AsyncMock(side_effect=AssertionError("oversized request reached upstream"))
    monkeypatch.setattr(service.ProxyService, "_connect_proxy_websocket", connect)
    body = {"type": "response.create", "model": "gpt-5.4", "instructions": "", "input": _hosted_turn()}
    with TestClient(app_instance) as client, client.websocket_connect(route) as ws:
        ws.send_text(json.dumps(body))
        event = ws.receive_json()
    assert event["type"] == "error" and event["status"] == 400
    _check_screenshot_error(event["error"], "payload_too_large")
    connect.assert_not_awaited()


@pytest.mark.asyncio
async def test_compaction_trigger_identifies_required_hosted_screenshots(async_client, monkeypatch):
    compact = AsyncMock(side_effect=AssertionError("untrimmable compaction was forwarded"))
    monkeypatch.setattr(service.ProxyService, "compact_responses", compact)
    response = await async_client.post(
        "/backend-api/codex/responses",
        json={
            "model": "gpt-5.4",
            "instructions": "",
            "input": [*_hosted_turn(), {"type": "compaction_trigger"}],
            "stream": True,
        },
    )
    assert response.status_code == 400
    _check_screenshot_error(response.json()["error"], "responses_compact_input_too_large")
    compact.assert_not_awaited()


@pytest.mark.parametrize("hosted", [False, True])
def test_direct_upstream_guard_only_names_inline_hosted_screenshots(monkeypatch, hosted):
    monkeypatch.setattr(proxy, "_UPSTREAM_RESPONSE_CREATE_MAX_BYTES", 512)
    items = _hosted_turn()
    if not hosted:
        items[-1]["output"] = {"type": "computer_screenshot", "file_id": "private-file-id"}
        items.append({"role": "user", "content": "computer_screenshot" * 40})
    with pytest.raises(proxy.ProxyResponseError) as exc:
        proxy._prepare_websocket_response_create_payload({"input": items})
    assert exc.value.status_code == 400
    if hosted:
        _check_screenshot_error(exc.value.payload["error"], "payload_too_large")
    else:
        assert "computer_screenshot" not in exc.value.payload["error"]["message"]
        assert "private-file-id" not in exc.value.payload["error"]["message"]
