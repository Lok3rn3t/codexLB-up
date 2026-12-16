"""Run inside the target host, container or pod to reach loopback-only drain controls."""

from __future__ import annotations

import argparse
import asyncio
import json
import re

import aiohttp
from pydantic import BaseModel

# Docker and Helm deployments using the 1.27.7 service run this command
# inside the replacement image before they reopen traffic.
_NUMBER = r"(0|[1-9][0-9]*)"
_VERSION = re.compile(rf"v?{_NUMBER}\.{_NUMBER}\.{_NUMBER}(?:(?:-beta\.|b)([1-9][0-9]*))?")


def _version(value: str) -> str:
    if len(value) > 64 or not (match := _VERSION.fullmatch(value)):
        raise ValueError("Invalid running version")
    core = ".".join(match.group(1, 2, 3))
    result = f"{core}-beta.{match[4]}" if match[4] else core
    if len(result) > 64:
        raise ValueError("Invalid running version")
    return result


def _json_object(raw: bytes | bytearray) -> dict[str, object]:
    """Reject ambiguous health checks, including repeated version fields."""

    def unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
        result = dict(pairs)
        if len(pairs) != len(result):
            raise ValueError("Duplicate JSON field")
        return result

    def invalid(_: str) -> None:
        raise ValueError("Invalid JSON constant")

    try:
        result = json.loads(raw.decode("utf-8"), object_pairs_hook=unique, parse_constant=invalid)
    except RecursionError:
        raise ValueError("Excessive JSON nesting") from None
    if not isinstance(result, dict):
        raise ValueError("Expected a JSON object")
    return result


async def _bounded_json(response: aiohttp.ClientResponse, limit: int) -> bytearray:
    """Check the declared and actual response size, including streamed replies."""
    if (
        response.status != 200
        or len(response.headers.getall("Content-Type", [])) != 1
        or response.content_type != "application/json"
        or "Content-Encoding" in response.headers
        or response.content_length is not None
        and response.content_length > limit
    ):
        raise ValueError("Invalid health response")
    data = bytearray()
    async for chunk in response.content.iter_chunked(65536):
        if len(data) + len(chunk) > limit:
            raise ValueError("Oversized health response")
        data.extend(chunk)
    return data


class _Health(BaseModel):
    status: str
    checks: dict[str, str]


async def _call(session: aiohttp.ClientSession, suffix: str, *, post: bool = False) -> dict[str, str]:
    async with session.request("POST" if post else "GET", suffix, allow_redirects=False) as response:
        payload = _Health.model_validate(_json_object(await _bounded_json(response, 65536)), strict=True)
        if payload.status != "ok":
            raise RuntimeError("Health probe failed")
        return payload.checks


async def _verify(session: aiohttp.ClientSession, action: str) -> str:
    if action == "drain":
        start = await _call(session, "/internal/drain/start", post=True)
        if start.get("draining") != "true" or start.get("shutdown_committed") != "false":
            raise RuntimeError("Cannot start reversible drain")
    elif action == "resume":
        if (await _call(session, "/internal/drain/stop", post=True)).get("draining") != "false":
            raise RuntimeError("Cannot resume instance")
    while True:
        checks = await _call(session, "/internal/drain/status")
        version = _version(checks.get("version", ""))
        expected = "true" if action == "drain" else "false"
        if (
            checks.get("draining") != expected
            or checks.get("bridge_drain_active") != expected
            or "http_bridge_activity_error" in checks
        ):
            raise RuntimeError("Cannot confirm drain state")
        if action != "drain":
            if (await _call(session, "/health/ready")).get("database") != "ok":
                raise RuntimeError("Instance is not ready")
            return version
        # The bridge is initialized lazily. A process that has never served a
        # proxy request omits all bridge counters, never just part of them.
        bridge = any(key.startswith("http_bridge_") for key in checks)
        if checks.get("in_flight") == "0" and (
            not bridge
            or (
                checks.get("http_bridge_restart_blocking") == "false"
                and checks.get("http_bridge_background_cleanup_tasks") == "0"
            )
        ):
            return version
        await asyncio.sleep(1)


async def _probe(action: str, port: int, timeout: int) -> str:
    # Include the initial mutation, every read and each retry in one budget.
    async with (
        asyncio.timeout(timeout),
        aiohttp.ClientSession(
            base_url=f"http://127.0.0.1:{port}",
            headers={"Accept-Encoding": "identity"},
            trust_env=False,
            auto_decompress=False,
            cookie_jar=aiohttp.DummyCookieJar(),
            timeout=aiohttp.ClientTimeout(total=5, ceil_threshold=10),
        ) as session,
    ):
        return await _verify(session, action)


def probe(action: str, *, port: int, timeout: int) -> str:
    if action not in ("ready", "resume", "drain") or not 1 <= port <= 65535 or not 1 <= timeout <= 3600:
        raise ValueError("Invalid probe configuration")
    try:
        return asyncio.run(_probe(action, port, timeout))
    except (aiohttp.ClientError, TimeoutError, ValueError):
        raise RuntimeError("Health probe failed") from None


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=2455)
    parser.add_argument("--timeout", type=int, default=120)
    parser.add_argument("action", choices=["ready", "drain", "resume"])
    args = parser.parse_args()
    print(probe(args.action, port=args.port, timeout=args.timeout))


if __name__ == "__main__":
    main()
