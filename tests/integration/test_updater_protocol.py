"""Exercise both sides of the operator protocol on disposable loopback listeners."""

from __future__ import annotations

import asyncio
import json
from collections.abc import AsyncGenerator, AsyncIterator
from contextlib import asynccontextmanager
from pathlib import Path
from unittest.mock import Mock, call

import pytest
import uvicorn
from aiohttp import web
from aiohttp.test_utils import TestServer
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient

from app import __version__
from app.cli import _load_http_protocol_class
from app.modules.runtime import updates
from app.updater import releases, server
from app.updater.backups import Backups
from app.updater.journal import Journal
from app.updater.manager import Manager
from app.updater.operations import Control, Driver
from app.updater.probe import probe
from app.updater.protocol import DEFAULT_POLICY
from app.updater.storage import Storage

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]
_TOKEN = "disposable-loopback-test-" + "x" * 32
_BASE = "/api/runtime/updates"


@asynccontextmanager
async def _serve(app: FastAPI) -> AsyncGenerator[int]:
    config = uvicorn.Config(
        app,
        host="127.0.0.1",
        port=0,
        http=_load_http_protocol_class(),
        proxy_headers=False,
        access_log=False,
        log_config=None,
        ws="none",
    )
    instance = uvicorn.Server(config)
    task = asyncio.create_task(instance.serve())
    try:
        async with asyncio.timeout(10):
            while not instance.started:
                if task.done():
                    await task
                    pytest.fail("Loopback server failed to start")
                await asyncio.sleep(0.01)
        yield instance.servers[0].sockets[0].getsockname()[1]
    finally:
        instance.should_exit = True
        await asyncio.wait_for(task, timeout=15)


async def test_dashboard_to_operator_round_trip(
    async_client: AsyncClient,
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    old, target = "1.27.6", "1.27.7"
    path = tmp_path / "client.json"
    monkeypatch.setattr(updates, "CLIENT_FILE", path)
    monkeypatch.setattr(updates, "get_runtime_version_service", Mock(side_effect=AssertionError("unexpected fallback")))
    monkeypatch.setattr(releases, "latest", Mock(return_value=target))
    monkeypatch.setattr(releases, "prepare", Mock(return_value="offline-artifact"))
    driver, control, backups = Mock(spec=Driver), Mock(spec=Control), Mock(spec=Backups)
    control.ready.return_value = old
    driver.stage.side_effect = lambda version, _, folder: (folder / "version").write_text(version)
    driver.capture.side_effect = lambda folder: (folder / "version").write_text(control.ready.return_value)
    driver.captured_version.side_effect = lambda folder: (folder / "version").read_text()
    driver.available.side_effect = lambda folder: (folder / "version").is_file()
    driver.activate.side_effect = lambda folder: setattr(
        control.ready, "return_value", (folder / "version").read_text()
    )
    backups.save.side_effect = lambda folder: (folder / "copy").write_bytes(b"offline")
    backups.available.side_effect = lambda folder: (folder / "copy").is_file()
    journal = Journal(tmp_path.resolve() / "state")
    try:
        storage = Storage(journal.root, driver, backups)
        manager = Manager(journal, "loopback", "docker", storage, control)
        async with _serve(server.create_server(manager, _TOKEN)) as port:
            path.touch(mode=0o600)
            path.write_text(json.dumps({"endpoint": f"http://127.0.0.1:{port}", "token": _TOKEN}))
            login = await async_client.post(
                "/api/dashboard-auth/password/setup", json={"password": "synthetic-updater-password-123"}
            )
            assert login.status_code == 200
            policy = DEFAULT_POLICY.model_dump(by_alias=True)
            configured = await async_client.put(_BASE + "/policy", json=policy)
            assert configured.status_code == 200 and configured.json()["policy"] == policy
            check = await async_client.post(_BASE + "/check", json={})
            assert check.json()["latestVersion"] == target and check.json()["updateAvailable"]
            assert (await async_client.post(_BASE + "/install", json={"version": old})).status_code == 409
            body = {"version": target}
            for action in ("install", "rollback", "cleanup"):
                queued = await async_client.post(f"{_BASE}/{action}", json=body)
                assert queued.status_code == 200 and _TOKEN not in queued.text
                job = queued.json()["active"]
                assert job["action"] == action
                async with asyncio.timeout(8):
                    while True:
                        status = (await async_client.get(_BASE)).json()
                        if status["active"] is None:
                            break
                        await asyncio.sleep(0.01)
                assert status["currentVersion"] == __version__
                assert (status["history"][0]["id"], status["history"][0]["status"]) == (job["id"], "succeeded")
                if action == "install":
                    assert status["points"][0]["canRollback"]
                    body = {"pointId": status["points"][0]["id"], "confirmDataLoss": True}
                else:
                    body = {"confirm": True}
            assert control.verify.call_args_list == [call(target), call(old)]
            assert control.unfence.call_count == 2
            backups.restore.assert_called_once()
            assert manager.status().current_version == old
    finally:
        journal.close()


async def test_probe_checks_live_application_drain_and_resume(app_instance: FastAPI) -> None:
    async with _serve(app_instance) as port:
        for action in ("ready", "drain", "resume", "ready"):
            version = await asyncio.to_thread(probe, action, port=port, timeout=5)
            assert version == releases.canonical_version(__version__)


async def test_operator_rejects_ambiguous_or_incomplete_commands(monkeypatch: pytest.MonkeyPatch) -> None:
    manager = Mock(spec=Manager)
    transport = ASGITransport(app=server.create_server(manager, _TOKEN))
    auth = ("authorization", "Bearer " + _TOKEN)
    content = ("content-type", "application/json")
    endpoint = "/updates/cleanup"
    body = b'{"confirm":true}'
    async with AsyncClient(transport=transport, base_url="http://testserver") as api:
        for code, headers, raw in (
            (401, [content], body),
            (401, [auth, auth, content], body),
            (415, [auth, content, content], body),
            (415, [auth, ("content-type", "text/plain")], body),
            (400, [auth, content, ("content-encoding", "gzip")], body),
            (400, [auth, content, ("transfer-encoding", "chunked")], body),
            (400, [auth, content, ("content-length", "2")], body),
            (400, [auth, content, ("content-length", "99")], body),
            (400, [auth, content], body + b" " * 4096),
            (422, [auth, content], b'{"confirm":false,"confirm":true}'),
            (422, [auth, content], b'{"confirm":"private operator detail"}'),
            (422, [auth, content], b"[" * 1400 + b"]" * 1400),
        ):
            response = await api.post(endpoint, headers=headers, content=raw)
            assert response.status_code == code and _TOKEN not in response.text
            assert "private operator detail" not in response.text

        async def stalled() -> AsyncIterator[bytes]:
            yield body[:1]
            await asyncio.Event().wait()

        monkeypatch.setattr(server, "_BODY_TIMEOUT", 0.05)
        async with asyncio.timeout(2):
            response = await api.post(endpoint, headers=[auth, content, ("content-length", "16")], content=stalled())
        assert response.status_code == 408
    manager.start.assert_not_called()


async def test_probe_refuses_oversized_ambiguous_and_incomplete_health_responses() -> None:
    status = {
        "status": "ok",
        "checks": {"version": "1.27.6", "draining": "false", "bridge_drain_active": "false", "in_flight": "0"},
    }
    valid = json.dumps(status).encode()

    async def receive(request: web.Request) -> web.Response:
        if request.path == "/health/ready":
            return web.json_response({"status": "ok", "checks": {"database": "ok"}})
        return web.Response(body=body, content_type="application/json")

    app = web.Application()
    app.router.add_get("/{path:.*}", receive)
    async with TestServer(app, host="127.0.0.1") as site:
        assert site.port
        for body in (
            valid + b" " * 65536,
            b'{"status":"error",' + valid[1:],
            valid.replace(b'"bridge_drain_active"', b'"unknown"'),
            valid.replace(b'"version"', b'"http_bridge_activity_error":"unavailable","version"'),
        ):
            with pytest.raises(RuntimeError):
                await asyncio.to_thread(probe, "ready", port=site.port, timeout=3)


async def test_probe_bounds_initial_request_as_well_as_polling() -> None:
    unblock = asyncio.Event()

    async def stall(_: web.Request) -> web.Response:
        await unblock.wait()
        return web.json_response({})

    app = web.Application()
    app.router.add_post("/internal/drain/start", stall)
    async with TestServer(app, host="127.0.0.1") as site:
        assert site.port
        try:
            async with asyncio.timeout(3):
                with pytest.raises(RuntimeError):
                    await asyncio.to_thread(probe, "drain", port=site.port, timeout=1)
        finally:
            unblock.set()
