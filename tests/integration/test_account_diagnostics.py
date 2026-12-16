from __future__ import annotations

import asyncio
import json
from contextlib import asynccontextmanager
from dataclasses import replace
from types import SimpleNamespace
from unittest.mock import AsyncMock, Mock

import aiohttp
import pytest

from app.core import conversation_archive
from app.core.auth.dashboard_access import Permission
from app.core.auth.refresh import RefreshError
from app.core.clients import proxy
from app.core.clients.http import get_http_client
from app.core.config.settings_cache import get_settings_cache
from app.core.openai.model_registry import get_model_registry
from app.core.upstream_proxy import UpstreamProxyRouteError
from app.core.upstream_proxy.types import ResolvedProxyEndpoint, ResolvedUpstreamRoute
from app.db.models import Account
from app.db.session import SessionLocal
from app.modules.accounts import api, diagnostics
from app.modules.accounts.auth_manager import AuthManager
from tests.integration.test_account_reserves import _weekly
from tests.integration.test_accounts_api_probe import _import_test_account
from tests.integration.test_dashboard_permission_gates import (
    _assert_permission_required,
    _principal_without,
    _use_principal,
)

pytestmark = [pytest.mark.asyncio, pytest.mark.integration]

_MODEL = "gpt-6.3-astra"
_REQUEST = {"model": _MODEL, "confirmUsage": True}


def _event(kind, **response):
    return ("data: " + json.dumps({"type": kind, "response": response}) + "\n\n").encode()


_CREATED = _event("response.created", id="r1", status="in_progress")
_DONE = _event("response.completed", id="r1", status="completed")


class _Stream:
    status = 200
    headers = {"content-type": "text/event-stream"}

    def __init__(self):
        self.frames = [_CREATED, _DONE]
        self.content = self
        self.release = Mock()
        self.sent = []
        self.reading = asyncio.Event()
        self.block = False

    async def iter_chunked(self, size):
        assert self.status == 200, "read a provider error body"
        self.reading.set()
        if self.block:
            await asyncio.Event().wait()
        for frame in self.frames:
            for offset in range(0, len(frame), size):
                yield frame[offset : offset + size]

    @asynccontextmanager
    async def post(self, url, **kwargs):
        self.sent.append((url, kwargs))
        try:
            yield self
        finally:
            self.release()


@pytest.fixture
async def target(async_client, monkeypatch):
    monkeypatch.setattr(get_model_registry(), "_snapshot", None)
    monkeypatch.setattr(proxy, "discover_native_egress_client", lambda: None)
    stream = _Stream()
    monkeypatch.setattr(get_http_client().session, "post", stream.post)
    account_id = await _import_test_account(async_client, email="test@example.org", account_id="acc_test")
    return f"/api/accounts/{account_id}/diagnostic", stream


@pytest.mark.parametrize("routed", [True, False])
@pytest.mark.parametrize("tier", [None, "priority", "ultrafast"])
async def test_selected_account_uses_one_bounded_http_stream(async_client, target, monkeypatch, routed, tier):
    url, stream = target
    stream.frames = [
        b": keepalive\n\n",
        _event("codex.keepalive"),
        _CREATED,
        _event("response.completed", id="r1", service_tier="fast", output_text="private output"),
    ]
    route = ResolvedUpstreamRoute("account_bound", "pool", ResolvedProxyEndpoint("ep", "http", "proxy.invalid", 8080))
    resolver = AsyncMock(return_value=route if routed else None)
    monkeypatch.setattr(diagnostics, "resolve_upstream_route", resolver)
    monkeypatch.setattr(conversation_archive, "resolve_archive_enabled", lambda _: True)
    monkeypatch.setattr(proxy, "_maybe_log_upstream_request_start", Mock(side_effect=AssertionError("logged payload")))
    monkeypatch.setattr(
        proxy, "_maybe_log_upstream_request_complete", Mock(side_effect=AssertionError("logged response"))
    )
    monkeypatch.setattr(proxy, "publish_live_usage", Mock(side_effect=AssertionError("published usage")))
    audit = Mock()
    monkeypatch.setattr(api.AuditService, "log_async", audit)

    async def request(method, url, **kwargs):
        assert method == "POST" and kwargs["route"] is route
        assert not conversation_archive.archive_enabled()
        stream.sent.append((url, kwargs))
        return stream

    client = SimpleNamespace(request=request, close=AsyncMock())
    monkeypatch.setattr(proxy, "create_codex_session", object)
    monkeypatch.setattr(proxy, "CodexClient", lambda *args, **kwargs: client)
    response = await async_client.post(url, json={**_REQUEST, "serviceTier": tier})
    assert response.status_code == 200, response.text
    assert "private output" not in response.text
    body = response.json()
    assert body["outcome"] == "completed" and body["httpStatus"] == 200
    assert 0 <= body["firstEventMs"] == body["responseCreatedMs"] <= body["elapsedMs"]
    assert body["requestedServiceTier"] == tier and body["actualServiceTier"] == "priority"
    assert body["model"] == _MODEL
    assert resolver.await_args is not None
    assert resolver.await_args.kwargs["account_id"] == url.split("/")[3]
    assert resolver.await_args.kwargs["scope"] == "account"
    assert conversation_archive.archive_enabled()
    assert client.close.await_count == int(routed)
    stream.release.assert_called_once_with()
    ((endpoint, kwargs),) = stream.sent
    assert endpoint.endswith("/codex/responses")
    assert ("route" in kwargs) is routed
    headers = {name.lower(): value for name, value in kwargs["headers"].items()}
    assert headers["chatgpt-account-id"] == "acc_test"
    assert headers["authorization"] == "Bearer access-token-not-a-real-secret"
    sent = kwargs["json"]
    assert sent.get("service_tier") == tier and sent["model"] == _MODEL
    assert sent["stream"] and not sent["store"] and not sent.get("tools")
    assert sent["instructions"] == "Respond with a single period."
    assert sent["reasoning"]["effort"] == "low"
    assert audit.call_args.args == ("account_diagnostic",)
    assert audit.call_args.kwargs["details"] == {"outcome": "completed", "http_status": 200}


@pytest.mark.parametrize(
    "frames,outcome",
    [
        ([], "incomplete"),
        ([b"data: oops\n\n", b"data: [DONE]\n\n"], "incomplete"),
        ([_CREATED], "incomplete"),
        ([_CREATED, _DONE], "completed"),
        ([_event("response.completed")], "incomplete"),
        ([_CREATED, _event("response.completed", id="r2")], "failed"),
        ([_event("response.failed", error={"message": "private error"})], "failed"),
        ([_event("response.incomplete", id="r1")], "incomplete"),
        ([_event("response.completed", id="r1", status="failed")], "failed"),
        ([_event("response.completed", id="r1", error={"code": "private error"})], "failed"),
        ([_event("response.completed", id="r1", service_tier="private error")], "completed"),
        ([_event("response.output_text.delta", text="x" * 65536)], "stream_limit"),
        ([_event("response.output_text.delta", text="x" * 49000)] * 6 + [_DONE], "stream_limit"),
    ],
)
async def test_only_real_terminal_success_counts(async_client, target, frames, outcome):
    url, stream = target
    stream.frames = frames
    response = await async_client.post(url, json={**_REQUEST, "serviceTier": "priority"})
    assert response.status_code == 200
    body = response.json()
    assert body["httpStatus"] == 200 and body["outcome"] == outcome, body
    assert body["actualServiceTier"] is None and "private error" not in response.text
    if not frames:
        assert body["firstEventMs"] is None
    stream.release.assert_called_once_with()


async def test_http_rejection_skips_body(async_client, target):
    url, stream = target
    stream.status = 429
    result = (await async_client.post(url, json=_REQUEST)).json()
    assert result["outcome"] == "http_error" and result["httpStatus"] == 429
    assert result["firstEventMs"] is None and not stream.reading.is_set()
    stream.release.assert_called_once_with()


@pytest.mark.parametrize("cancel", [True, False])
async def test_cancel_and_timeout_release_the_stream(async_client, target, monkeypatch, cancel):
    url, stream = target
    stream.block = True
    if not cancel:
        monkeypatch.setattr(diagnostics, "_TIMEOUT_SECONDS", 1)
    task = asyncio.create_task(async_client.post(url, json=_REQUEST))
    await asyncio.wait_for(stream.reading.wait(), 5)
    if cancel:
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    else:
        result = (await task).json()
        assert result["outcome"] == "timeout" and result["httpStatus"] == 200
    stream.release.assert_called_once_with()


@pytest.mark.parametrize(
    "payload",
    [
        {"model": _MODEL},
        {**_REQUEST, "confirmUsage": False},
        {**_REQUEST, "confirmUsage": 1},
        {**_REQUEST, "input": "arbitrary"},
        {**_REQUEST, "serviceTier": "auto"},
    ],
)
async def test_requires_strict_confirmation_and_a_fixed_request(async_client, target, payload):
    url, stream = target
    response = await async_client.post(url, json=payload)
    assert response.status_code in (400, 422)
    assert not stream.sent


async def test_requires_account_write(async_client, target, app_instance, monkeypatch):
    url, stream = target
    _use_principal(app_instance, monkeypatch, _principal_without(Permission.ACCOUNTS_WRITE))
    result = await async_client.post(url, json=_REQUEST)
    _assert_permission_required(result, Permission.ACCOUNTS_WRITE)
    assert not stream.sent


@pytest.mark.parametrize(
    "block", ["absent", "external", "unsupported", "model", "plan", "tier", "priority", "ultrafast"]
)
async def test_catalog_and_speed_policy_before_dispatch(async_client, target, monkeypatch, block):
    url, stream = target
    registry = get_model_registry()
    model = registry.get_models_with_fallback()[_MODEL]
    if block == "absent":
        monkeypatch.setattr(registry, "get_models_with_fallback", lambda: {})
    elif block in ("external", "unsupported"):
        entry = (
            replace(model, source_kind="model_source")
            if block == "external"
            else replace(model, supported_in_api=False)
        )
        monkeypatch.setattr(registry, "get_models_with_fallback", lambda: {_MODEL: entry})
    elif block == "plan":
        monkeypatch.setattr(registry, "plan_types_for_model_service_tier", lambda *_: frozenset({"free"}))
    elif block in ("model", "tier"):
        method = "account_ids_for_model" if block == "model" else "account_ids_for_model_service_tier"
        monkeypatch.setattr(registry, method, lambda *_: frozenset({"another-account"}))
    else:
        settings = await get_settings_cache().get()
        field = "prohibit_fast_mode" if block == "priority" else "prohibit_ultrafast_mode"
        monkeypatch.setattr(settings, field, True)
    tier = "ultrafast" if block == "ultrafast" else "priority"
    response = await async_client.post(url, json={**_REQUEST, "serviceTier": tier})
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "account_diagnostic_blocked"
    assert not stream.sent


@pytest.mark.parametrize("age", [0, 600])
async def test_diagnostic_respects_a_reserve_set_during_route_lookup(async_client, target, monkeypatch, age):
    url, stream = target
    path = url.removesuffix("/diagnostic")
    await _weekly(path.split("/")[-1], 85, age=age)

    async def reserve_during_lookup(*args, **kwargs):
        assert (await async_client.patch(path, json={"reserveSecondaryPercent": 15})).status_code == 200

    with monkeypatch.context() as patch:
        patch.setattr(diagnostics, "resolve_upstream_route", reserve_during_lookup)
        response = await async_client.post(url, json=_REQUEST)
    assert response.status_code == 409
    assert response.json()["error"]["code"] == "account_diagnostic_blocked"
    assert "reserve" in response.json()["error"]["message"]
    assert not stream.sent
    assert (await async_client.patch(path, json={"reserveSecondaryPercent": 0})).status_code == 200
    assert (await async_client.post(url, json=_REQUEST)).json()["outcome"] == "completed"
    assert len(stream.sent) == 1


@pytest.mark.parametrize("change", ["pause", "replacement"])
async def test_recheck_account_after_resolving_route(async_client, target, monkeypatch, change):
    url, stream = target
    assert (await async_client.post("/api/accounts/missing/diagnostic", json=_REQUEST)).status_code == 404

    async def change_account(*args, **kwargs):
        if change == "pause":
            assert (await async_client.post(url.replace("/diagnostic", "/pause"))).status_code == 200
        else:
            async with SessionLocal() as session:
                account = await session.get(Account, kwargs["account_id"])
                assert account is not None
                account.chatgpt_account_id = "other"
                await session.commit()

    monkeypatch.setattr(diagnostics, "resolve_upstream_route", change_account)
    assert (await async_client.post(url, json=_REQUEST)).status_code == 409
    assert not stream.sent


@pytest.mark.parametrize("failure", ["route_error", "refresh", "transport_error"])
async def test_before_headers_no_fallback_or_provider_text(async_client, target, monkeypatch, failure):
    url, stream = target
    if failure == "route_error":
        monkeypatch.setattr(
            diagnostics, "resolve_upstream_route", AsyncMock(side_effect=UpstreamProxyRouteError("private"))
        )
    elif failure == "refresh":
        monkeypatch.setattr(AuthManager, "ensure_fresh", AsyncMock(side_effect=RefreshError("auth", "private", False)))
    else:
        monkeypatch.setattr(
            get_http_client().session, "post", Mock(side_effect=aiohttp.ClientConnectionError("private"))
        )
    response = await async_client.post(url, json=_REQUEST)
    assert "private" not in response.text and not stream.sent
    if failure == "refresh":
        assert response.status_code == 409
        assert response.json()["error"]["code"] == "account_diagnostic_refresh_failed"
    else:
        body = response.json()
        assert body["outcome"] == failure and body["httpStatus"] is None and body["firstEventMs"] is None
