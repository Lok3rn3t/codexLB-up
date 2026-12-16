"""Dashboard update authorization, audit and the operator HTTP boundary."""

from __future__ import annotations

import asyncio
import json
import os
from collections.abc import AsyncIterator
from datetime import UTC, datetime
from pathlib import Path
from unittest.mock import AsyncMock

import pytest
import pytest_asyncio
from aiohttp import web
from aiohttp.test_utils import TestServer
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select

from app import __version__
from app.core.auth.dashboard_access import PRESET_ROLE_IDS, PresetRoleSlug
from app.core.config.settings import get_settings
from app.db.models import AuditLog
from app.db.session import SessionLocal
from app.modules.dashboard_auth import service as auth_service
from app.modules.runtime import api, updates
from app.modules.runtime.schemas import LATEST_RELEASE_PAGE_URL, RuntimeVersionResponse
from app.updater.server import create_server

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
BASE = "/api/runtime/updates"
TOKEN = "loopback-operator-fixture-" + "x" * 32
PASSWORD = {"password": "synthetic-password-123"}
POINT = "a" * 32
POLICY = {
    "channel": "beta",
    "autoUpdate": True,
    "scheduleUtc": "21:35",
    "autoCleanup": False,
    "keepVersions": 0,
    "keepBackups": 2,
    "backupDays": 14,
}
MUTATIONS = [
    ("PUT", "/policy", POLICY),
    ("POST", "/install", {"version": "1.28.0-beta.2"}),
    ("POST", "/rollback", {"pointId": POINT, "confirmDataLoss": True}),
    ("POST", "/cleanup", {"confirm": True}),
]
ROUTES = [("GET", "", None), ("POST", "/check", {}), *MUTATIONS]
STATUS = {
    "availability": "ready",
    "deployment": "helm",
    "currentVersion": "1.25.0",
    "latestVersion": "1.28.0-beta.2",
    "releaseUrl": "https://github.com/Lok3rn3t/codexLB-up/releases/tag/v1.28.0-beta.2",
    "checkedAt": "2026-12-02T00:00:00Z",
    "updateAvailable": True,
    "policy": POLICY,
    "storageBytes": 321,
    "points": [
        {"id": POINT, "version": "1.27.5", "createdAt": "2026-12-01T00:00:00Z", "sizeBytes": 321, "canRollback": True}
    ],
    "active": None,
    "history": [
        {
            "id": "b" * 32,
            "action": "install",
            "fromVersion": "1.27.5",
            "toVersion": "1.27.6",
            "phase": "complete",
            "status": "succeeded",
            "startedAt": "2026-12-01T00:00:00Z",
            "finishedAt": "2026-12-01T00:01:00Z",
            "cleanupIncomplete": False,
            "message": None,
        }
    ],
}


class _Operator:
    def __init__(self, path: Path) -> None:
        self.path = path
        self.calls: list[tuple[str, str, object]] = []
        self.status = 200
        self.body = json.dumps(STATUS).encode()
        self.origin = ""
        self.version = AsyncMock()
        self.version.get_version_status.return_value = RuntimeVersionResponse(
            current_version="1.27.5",
            latest_version="1.27.6",
            update_available=True,
            checked_at=datetime(2026, 12, 2, tzinfo=UTC),
        )

    def connect(self, *, token: str = TOKEN, origin: str | None = None) -> None:
        self.path.touch(mode=0o600)
        self.path.write_text(json.dumps({"endpoint": origin or self.origin, "token": token}), encoding="utf-8")

    async def receive(self, request: web.Request) -> web.Response:
        raw = await request.read()
        self.calls.append((request.method, request.path_qs, json.loads(raw) if raw else None))
        if request.headers.getall("Authorization", []) != ["Bearer " + TOKEN]:
            return web.Response(status=401, text="private operator detail")
        assert not request.cookies and "X-Forwarded-Host" not in request.headers
        if request.path == "/redirected":
            return web.Response(body=self.body)
        if self.status == 307:
            raise web.HTTPTemporaryRedirect("/redirected")
        return web.Response(status=self.status, body=self.body, content_type="application/json")


@pytest_asyncio.fixture
async def operator(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[_Operator]:
    agent = _Operator(tmp_path / "client.json")
    monkeypatch.setattr(updates, "CLIENT_FILE", agent.path)
    monkeypatch.setattr(api, "get_runtime_version_service", lambda: agent.version)
    monkeypatch.setattr(updates, "get_runtime_version_service", lambda: agent.version)
    monkeypatch.setattr(updates, "_last_refresh", float("-inf"))
    server = web.Application()
    server.router.add_route("*", "/{path:.*}", agent.receive)
    async with TestServer(server, host="127.0.0.1") as loopback:
        agent.origin = str(loopback.make_url("/")).rstrip("/")
        agent.connect()
        yield agent


async def _admin(client: AsyncClient) -> str:
    response = await client.post("/api/dashboard-auth/password/setup", json=PASSWORD)
    assert response.status_code == 200, response.text
    return response.json()["user"]["id"]


async def _audit() -> list[AuditLog]:
    async with SessionLocal() as session:
        rows = await session.scalars(select(AuditLog).where(AuditLog.action == "deployment_update_requested"))
        return list(rows)


async def test_updates_unconfigured_manual_check_and_rate_limit(operator: _Operator, async_client: AsyncClient) -> None:
    operator.path.unlink()
    await _admin(async_client)
    for method, suffix, payload in [*ROUTES[:2], ROUTES[1]]:
        response = await async_client.request(method, BASE + suffix, json=payload)
        assert response.status_code == 200, response.text
        status = response.json()
        assert status["availability"] == "unconfigured" and status["deployment"] is None
        assert status["currentVersion"] == "1.27.5" and status["latestVersion"] == "1.27.6"
        assert status["updateAvailable"] and status["releaseUrl"] == LATEST_RELEASE_PAGE_URL
        assert status["policy"]["autoUpdate"] is False and status["points"] == []
    operator.version.invalidate.assert_awaited_once_with()
    for method, suffix, payload in MUTATIONS:
        response = await async_client.request(method, BASE + suffix, json=payload)
        assert response.status_code == 409 and response.json()["error"]["code"] == "updater_not_configured"
    assert not operator.calls and not await _audit()


@pytest.mark.parametrize("mode", ["standard", "disabled"])
async def test_updates_implicit_or_disabled_auth_cannot_contact_operator(
    operator: _Operator, async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch, mode: str
) -> None:
    monkeypatch.setenv("CODEX_LB_DASHBOARD_AUTH_MODE", mode)
    get_settings.cache_clear()
    try:
        for method, suffix, payload in ROUTES:
            response = await async_client.request(method, BASE + suffix, json=payload)
            if suffix in ("", "/check"):
                assert response.status_code == 200 and response.json()["availability"] == "authentication_required"
            else:
                assert (
                    response.status_code == 403 and response.json()["error"]["code"] == "update_authentication_required"
                )
        assert not operator.calls and not await _audit()
    finally:
        get_settings.cache_clear()


async def test_updates_require_security_write_even_for_status(
    operator: _Operator, async_client: AsyncClient, app_instance: FastAPI
) -> None:
    await _admin(async_client)
    async with AsyncClient(transport=ASGITransport(app=app_instance), base_url="http://testserver") as other:
        for method, suffix, payload in ROUTES:
            assert (await other.request(method, BASE + suffix, json=payload)).status_code == 401
        invite = await async_client.post(
            "/api/dashboard-users",
            json={"username": "update-operator", "roleId": PRESET_ROLE_IDS[PresetRoleSlug.OPERATOR]},
        )
        assert invite.status_code == 201
        accepted = await other.post(
            "/api/dashboard-auth/invite/accept", json={"token": invite.json()["invite"]["token"], **PASSWORD}
        )
        assert accepted.status_code == 200
        assert (await other.get("/api/runtime/version")).status_code == 200
        for method, suffix, payload in ROUTES:
            response = await other.request(method, BASE + suffix, json=payload)
            assert response.status_code == 403
            assert response.json()["error"]["param"] == "security:write"
    assert (await async_client.put("/api/settings", json={"guestAccessEnabled": True})).status_code == 200
    async with AsyncClient(transport=ASGITransport(app=app_instance), base_url="http://testserver") as guest:
        assert (await guest.post("/api/dashboard-auth/guest/login", json={})).status_code == 200
        for method, suffix, payload in ROUTES:
            response = await guest.request(method, BASE + suffix, json=payload)
            assert response.status_code == 403
    assert not operator.calls and not await _audit()


async def test_updates_expired_step_up_allows_reads_only(
    operator: _Operator, async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    now = 1_800_000_000
    monkeypatch.setattr(auth_service, "time", lambda: now)
    await _admin(async_client)
    now += 301
    assert (await async_client.get(BASE)).status_code == 200
    for method, suffix, payload in ROUTES[1:]:
        blocked = await async_client.request(method, BASE + suffix, json=payload)
        assert blocked.status_code == 403 and blocked.json()["error"]["code"] == "step_up_required"
        assert blocked.json()["error"]["param"] == "security:write"
    assert operator.calls == [("GET", "/updates", None)] and not await _audit()
    assert (await async_client.post("/api/dashboard-auth/step-up", json=PASSWORD)).status_code == 200
    assert (await async_client.post(BASE + "/check", json={})).status_code == 200


async def test_updates_forward_only_allowed_contract_and_audit_admin(
    operator: _Operator, async_client: AsyncClient
) -> None:
    user = await _admin(async_client)
    for method, suffix, payload in ROUTES:
        response = await async_client.request(
            method,
            BASE + suffix,
            json=payload,
            params={"endpoint": operator.origin + "/redirected"},
            headers={"Authorization": "Bearer synthetic-browser-credential"},
        )
        assert response.status_code == 200, response.text
        assert response.json() == {**STATUS, "currentVersion": __version__}
        if method == "GET":
            assert response.headers["cache-control"] == "no-store"
        assert TOKEN not in response.text and operator.origin not in response.text
    assert operator.calls == [(method, "/updates" + suffix, payload) for method, suffix, payload in ROUTES]
    operator.version.get_version_status.assert_not_awaited()
    audit = await _audit()
    assert sorted(json.loads(row.details or "{}")["action"] for row in audit) == [
        "cleanup",
        "install",
        "policy",
        "rollback",
    ]
    for row in audit:
        assert (row.actor_user_id, row.actor_role_slug, row.auth_method, row.severity) == (
            user,
            "admin",
            "password",
            "warning",
        )
        assert set(json.loads(row.details or "{}")) == {"action"}


async def test_updates_reject_untrusted_fields_and_false_confirmations(
    operator: _Operator, async_client: AsyncClient
) -> None:
    await _admin(async_client)
    for suffix, payload in (
        ("/check", {"command": "install"}),
        ("/check", {"endpoint": operator.origin}),
        ("/install", {"version": "1.27.6", "image": "other"}),
        ("/install", {"version": "v1.27.6"}),
        ("/install", {"version": "1.27.6-beta.0"}),
        ("/install", {"version": "../1.27.6"}),
        ("/policy", {**POLICY, "keepVersions": 11}),
        ("/policy", {**POLICY, "scheduleUtc": "24:00"}),
        ("/policy", {**POLICY, "autoUpdate": 1}),
        ("/policy", {**POLICY, "host": "127.0.0.1"}),
        ("/cleanup", {"confirm": False}),
        ("/cleanup", {"confirm": "true"}),
        ("/cleanup", {"confirm": True, "path": "tmp"}),
        ("/rollback", {"pointId": POINT}),
        ("/rollback", {"pointId": POINT, "confirmDataLoss": False}),
        ("/rollback", {"pointId": POINT, "confirmDataLoss": "true"}),
        ("/rollback", {"pointId": POINT, "confirmDataLoss": True, "confirm_data_loss": False}),
        ("/rollback", {"pointId": "../point", "confirmDataLoss": True}),
    ):
        response = await async_client.request("PUT" if suffix == "/policy" else "POST", BASE + suffix, json=payload)
        assert response.status_code == 422, (suffix, response.text)
    assert not operator.calls and not await _audit()


async def test_updates_reject_bad_updater_responses_and_redirects(
    operator: _Operator, async_client: AsyncClient
) -> None:
    await _admin(async_client)
    for code, body in (
        (307, b""),
        (500, TOKEN.encode()),
        (200, b"not-json"),
        (200, json.dumps({**STATUS, "debug": TOKEN}).encode()),
        (200, json.dumps({**STATUS, "releaseUrl": operator.origin}).encode()),
        (200, b" " * 1_048_577 + json.dumps(STATUS).encode()),
    ):
        operator.calls.clear()
        operator.status, operator.body = code, body
        fallback = await async_client.get(BASE)
        assert fallback.status_code == 200 and fallback.json()["availability"] == "unavailable"
        response = await async_client.post(BASE + "/check", json={})
        assert response.status_code == 503 and response.json()["error"]["code"] == "updater_unavailable"
        assert TOKEN not in response.text + fallback.text
        assert operator.calls == [("GET", "/updates", None), ("POST", "/updates/check", {})]


async def test_updates_conflict_bad_auth_and_invalid_connection(operator: _Operator, async_client: AsyncClient) -> None:
    await _admin(async_client)
    operator.status = 409
    operator.body = TOKEN.encode()
    conflict = await async_client.post(BASE + "/install", json={"version": "1.27.6"})
    assert conflict.status_code == 409 and conflict.json()["error"]["code"] == "update_conflict"
    assert TOKEN not in conflict.text
    operator.connect(token=TOKEN + "-wrong")
    assert (await async_client.get(BASE)).json()["availability"] == "unavailable"
    failed = await async_client.post(BASE + "/cleanup", json={"confirm": True})
    assert failed.status_code == 503 and failed.json()["error"]["code"] == "updater_unavailable"
    assert "private operator detail" not in failed.text
    assert len(operator.calls) == 3
    operator.calls.clear()
    for invalid in (
        {"token": "short"},
        {"origin": operator.origin + "/other"},
        {"origin": operator.origin + "?target=other"},
    ):
        operator.connect(**invalid)
        assert (await async_client.get(BASE)).json()["availability"] == "unavailable"
        assert (await async_client.post(BASE + "/check", json={})).status_code == 503
    assert not operator.calls


async def test_updates_lost_response_does_not_repeat_admin_action(
    operator: _Operator, async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    user = await _admin(async_client)
    timeout = AsyncMock(side_effect=TimeoutError(TOKEN))
    monkeypatch.setattr(updates, "contact", timeout)
    response = await async_client.post(BASE + "/rollback", json={"pointId": POINT, "confirmDataLoss": True})
    assert response.status_code == 503 and response.json()["error"]["code"] == "updater_unavailable"
    assert TOKEN not in response.text
    timeout.assert_awaited_once()
    (row,) = await _audit()
    assert row.actor_user_id == user and json.loads(row.details or "{}") == {"action": "rollback"}
    manual = await async_client.get(BASE)
    assert manual.status_code == 200 and manual.json()["availability"] == "unavailable"
    assert manual.json()["releaseUrl"] == LATEST_RELEASE_PAGE_URL and not operator.calls


async def test_operator_origin_and_token_must_be_unambiguous(operator: _Operator) -> None:
    for origin in (
        "https://updates.default.svc.cluster.local:9467",
        "https://[2001:db8::1]",
        "http://[::1]:9467",
        operator.origin,
    ):
        operator.connect(origin=origin)
        connection = updates._connection()
        assert connection and connection.endpoint == origin
    for origin in (
        "http://updater.example",
        "http://localhost",
        "http://127.0.0.1:0",
        "http://127.0.0.1:",
        "http://[::1]other",
        "https://user@updater.example",
        "https://updater.example?query",
        "https://updater.example#fragment",
        "https://updater.example%2fother",
        "https://updater.example/path",
        "https://[::1%25zone]",
        "https://updater.example\\other",
        "https://updater.example\n",
    ):
        operator.connect(origin=origin)
        with pytest.raises(ValueError):
            updates._connection()
    for token in ("x" * 31, "x" * 257, TOKEN + "\r\n", TOKEN + "\0", TOKEN + "\x7f", TOKEN + "é", TOKEN + " "):
        operator.connect(token=token)
        with pytest.raises(ValueError):
            updates._connection()
        with pytest.raises(ValueError):
            create_server(AsyncMock(), token)
    assert not operator.calls


async def test_client_file_size_format_and_secret_rotation(operator: _Operator) -> None:
    valid = operator.path.read_bytes()
    for invalid in (b" " * 4096 + valid, b'{"token":"other",' + valid[1:], b"\xff"):
        operator.path.write_bytes(invalid)
        with pytest.raises(ValueError):
            updates._connection()
    operator.path.unlink()
    projection = operator.path.parent / "..data"
    projection.mkdir()
    secret = projection / operator.path.name
    secret.touch(mode=0o600)
    secret.write_bytes(valid)
    if os.name == "posix":
        secret.chmod(0o440)
    try:
        operator.path.symlink_to(Path("..data") / secret.name)
    except OSError:
        if os.name != "nt":
            raise
        # Windows hosts without developer mode can still test atomic replacement.
        secret.replace(operator.path)
        secret = operator.path
    initial = updates._connection()
    assert initial and initial.token.get_secret_value() == TOKEN
    replacement = projection / "next"
    replacement.touch(mode=0o600)
    replacement.write_text(json.dumps({"endpoint": operator.origin, "token": TOKEN + "-rotated"}))
    if os.name == "posix":
        replacement.chmod(0o440)
    replacement.replace(secret)
    rotated = updates._connection()
    assert rotated and rotated.token.get_secret_value() == TOKEN + "-rotated"


@pytest.mark.skipif(os.name != "posix", reason="Requires POSIX file permissions")
async def test_updater_client_requires_a_private_or_group_readable_secret(
    operator: _Operator, async_client: AsyncClient
) -> None:
    await _admin(async_client)
    for mode in (0o644, 0o444, 0o660, 0o606, 0o666):
        operator.path.chmod(mode)
        response = await async_client.post(BASE + "/cleanup", json={"confirm": True})
        assert response.status_code == 503 and TOKEN not in response.text
    assert not operator.calls
    for mode in (0o600, 0o400, 0o640, 0o440):
        operator.path.chmod(mode)
        assert (await async_client.get(BASE)).json()["availability"] == "ready"


async def test_untrusted_status_cannot_echo_operator_diagnostics(
    operator: _Operator, async_client: AsyncClient
) -> None:
    await _admin(async_client)
    history, points = STATUS["history"], STATUS["points"]
    assert isinstance(history, list) and isinstance(points, list)
    operator.body = json.dumps({**STATUS, "history": [{**history[0], "message": TOKEN}]}).encode()
    sanitized = await async_client.get(BASE)
    assert sanitized.json()["history"][0]["message"] is None
    assert TOKEN not in sanitized.text
    for changes in (
        {"checkedAt": "2026-12-02T00:00:00"},
        {"currentVersion": "untrusted"},
        {"releaseUrl": "https://github.com/Lok3rn3t/codexLB-up/releases/tag/v1.1.1"},
        {"updateAvailable": False},
        {"points": points * 2},
        {"storageBytes": 2**53},
        {"history": [{**history[0], "status": "running"}]},
    ):
        operator.body = json.dumps({**STATUS, **changes}).encode()
        response = await async_client.post(BASE + "/check", json={})
        assert response.status_code == 503 and "untrusted" not in response.text


async def test_policy_disconnect_and_action_timeout_never_replay(
    operator: _Operator, async_client: AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    await _admin(async_client)
    calls: list[str] = []
    release = asyncio.Event()

    async def accept(request: web.Request) -> web.Response:
        await request.read()
        calls.append(request.path)
        if request.method == "PUT":
            assert request.transport
            request.transport.close()
        else:
            await release.wait()
        return web.json_response(STATUS)

    app = web.Application()
    app.router.add_route("*", "/{path:.*}", accept)
    async with TestServer(app, host="127.0.0.1") as site:
        operator.connect(origin=str(site.make_url("/")).rstrip("/"))
        try:
            async with asyncio.timeout(4):
                lost = await async_client.put(BASE + "/policy", json=POLICY)
                monkeypatch.setattr(updates, "_ACTION_TIMEOUT", 0.2)
                stalled = await async_client.post(BASE + "/cleanup", json={"confirm": True})
        finally:
            release.set()
    assert (lost.status_code, stalled.status_code) == (503, 503)
    assert calls == ["/updates/policy", "/updates/cleanup"]


async def test_chunked_operator_response_has_an_actual_size_limit(
    operator: _Operator, async_client: AsyncClient
) -> None:
    await _admin(async_client)

    async def receive(request: web.Request) -> web.StreamResponse:
        response = web.StreamResponse(headers={"Content-Type": "application/json"})
        response.enable_chunked_encoding()
        await response.prepare(request)
        await response.write(b" " * 1_048_576)
        await response.write(operator.body)
        await response.write_eof()
        return response

    app = web.Application()
    app.router.add_post("/updates/check", receive)
    async with TestServer(app, host="127.0.0.1") as site:
        operator.connect(origin=str(site.make_url("/")).rstrip("/"))
        response = await async_client.post(BASE + "/check", json={})
    assert response.status_code == 503 and response.json()["error"]["code"] == "updater_unavailable"
