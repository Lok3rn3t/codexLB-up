"""Private operator API. Only the dashboard backend holds a client credential."""

from __future__ import annotations

import asyncio
import hmac
import threading
from collections.abc import AsyncGenerator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.responses import JSONResponse
from starlette.middleware.base import RequestResponseEndpoint
from starlette.requests import ClientDisconnect
from starlette.responses import Response

from app.updater.manager import Conflict, Manager
from app.updater.protocol import (
    Check,
    Cleanup,
    Contract,
    Install,
    Policy,
    Rollback,
    Status,
    json_object,
    validate_token,
)

_BODY_LIMIT = 4096
_BODY_TIMEOUT = 5


def _payload[T: Contract](model: type[T]) -> Callable[[Request], Awaitable[T]]:
    async def bounded(request: Request) -> T:
        data = bytearray()
        length = int(request.headers["content-length"])
        try:
            async with asyncio.timeout(_BODY_TIMEOUT):
                async for part in request.stream():
                    if len(data) + len(part) > length:
                        raise HTTPException(400)
                    data.extend(part)
        except TimeoutError:
            raise HTTPException(408) from None
        except ClientDisconnect:
            raise HTTPException(400) from None
        if len(data) != length:
            raise HTTPException(400)
        try:
            return model.model_validate(json_object(data))
        except ValueError:
            # Never include submitted credentials or operator parameters in errors.
            raise HTTPException(422) from None

    return bounded


def create_server(manager: Manager, token: str) -> FastAPI:
    validate_token(token)
    expected = f"Bearer {token}".encode("ascii")

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None]:
        stop = threading.Event()
        worker = threading.Thread(target=manager.worker, args=(stop,), name="deployment-updater")
        worker.start()
        try:
            yield
        finally:
            stop.set()
            manager.wake()
            await asyncio.to_thread(worker.join)

    api = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None, redirect_slashes=False)

    @api.middleware("http")
    async def guard(request: Request, call_next: RequestResponseEndpoint) -> Response:
        authorization = request.headers.getlist("authorization")
        if len(authorization) != 1 or not hmac.compare_digest(authorization[0].encode("latin-1"), expected):
            return Response(status_code=401)
        lengths = request.headers.getlist("content-length")
        length = lengths[0] if lengths else "0"
        if (
            request.scope["query_string"]
            or "transfer-encoding" in request.headers
            or "content-encoding" in request.headers
            or len(lengths) > 1
            or not length.isascii()
            or not length.isdecimal()
            or len(length) > 4
            or int(length) > _BODY_LIMIT
            or (request.method == "GET" and int(length))
            or (request.method in ("POST", "PUT") and not int(length))
        ):
            return Response(status_code=400)
        types = request.headers.getlist("content-type")
        if request.method in ("POST", "PUT") and (
            len(types) != 1 or types[0].partition(";")[0].strip().lower() != "application/json"
        ):
            return Response(status_code=415)
        result = await call_next(request)
        result.headers["Cache-Control"] = "no-store"
        return result

    @api.exception_handler(Conflict)
    async def conflict(_: Request, _exc: Conflict) -> Response:
        return Response(status_code=409)

    @api.exception_handler(Exception)
    async def unavailable(_: Request, _exc: Exception) -> Response:
        return JSONResponse({"error": "updater_unavailable"}, status_code=503)

    @api.get("/updates")
    def status() -> Status:
        return manager.status()

    @api.post("/updates/check")
    def check(_: Check = Depends(_payload(Check))) -> Status:
        return manager.check()

    @api.put("/updates/policy")
    def policy(payload: Policy = Depends(_payload(Policy))) -> Status:
        return manager.configure(payload)

    @api.post("/updates/install")
    def install(payload: Install = Depends(_payload(Install))) -> Status:
        return manager.start("install", version=payload.version)

    @api.post("/updates/rollback")
    def rollback(payload: Rollback = Depends(_payload(Rollback))) -> Status:
        return manager.start("rollback", point_id=payload.point_id)

    @api.post("/updates/cleanup")
    def cleanup(_: Cleanup = Depends(_payload(Cleanup))) -> Status:
        return manager.start("cleanup")

    return api
