from __future__ import annotations

import pytest
from fastapi import FastAPI, Request, WebSocket

from app import dependencies

pytestmark = pytest.mark.unit


def test_failed_proxy_initialization_can_retry_per_application(monkeypatch):
    app = FastAPI()
    other = FastAPI()
    attempts = 0

    class Proxy(dependencies.ProxyService):
        def __init__(self, *, repo_factory):
            nonlocal attempts
            attempts += 1
            if attempts == 1:
                raise RuntimeError("Initialization failed")
            super().__init__(repo_factory=repo_factory)

    monkeypatch.setattr(dependencies, "ProxyService", Proxy)
    request = Request({"type": "http", "app": app})

    async def unused(*args):
        raise AssertionError("Resolving a dependency should not use the network")

    websocket = WebSocket({"type": "websocket", "app": app}, receive=unused, send=unused)
    with pytest.raises(RuntimeError, match="Initialization failed"):
        dependencies.get_proxy_context(request)
    assert not hasattr(app.state, "proxy_service")

    service = dependencies.get_proxy_websocket_context(websocket).service
    assert dependencies.get_proxy_context(request).service is service
    assert dependencies.get_proxy_service_for_app(other) is not service
    assert attempts == 3
