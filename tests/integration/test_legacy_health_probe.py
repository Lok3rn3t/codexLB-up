"""The old readiness command remains usable during a replacement already in flight."""

from __future__ import annotations

import asyncio
import importlib.util
import json
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager

import pytest
import uvicorn
from aiohttp import web
from aiohttp.test_utils import TestServer
from fastapi import FastAPI

from app import __version__
from app.cli import _load_http_protocol_class
from app.updater.probe import probe

pytestmark = pytest.mark.integration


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


@pytest.mark.asyncio
async def test_probe_checks_live_application_drain_and_resume(app_instance: FastAPI) -> None:
    async with _serve(app_instance) as port:
        for action in ("ready", "drain", "resume", "ready"):
            version = await asyncio.to_thread(probe, action, port=port, timeout=5)
            assert version == __version__


@pytest.mark.asyncio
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
            valid.replace(b'"1.27.6"', b'"1.27.6-invalid"'),
            valid.replace(b'"1.27.6"', b'"1.27.6","version":"1.27.7"'),
            b'{"status":"error",' + valid[1:],
            valid.replace(b'"bridge_drain_active"', b'"unknown"'),
            valid.replace(b'"version"', b'"http_bridge_activity_error":"unavailable","version"'),
        ):
            with pytest.raises(RuntimeError):
                await asyncio.to_thread(probe, "ready", port=site.port, timeout=3)
        for source in (b"1.27.6b2", b"v1.27.6-beta.2"):
            body = valid.replace(b"1.27.6", source)
            assert await asyncio.to_thread(probe, "ready", port=site.port, timeout=3) == "1.27.6-beta.2"


def test_legacy_probe_does_not_expose_an_operator_entry_point() -> None:
    assert importlib.util.find_spec("app.updater.__main__") is None
    assert importlib.util.find_spec("app.modules.runtime.updates") is None


@pytest.mark.asyncio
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
