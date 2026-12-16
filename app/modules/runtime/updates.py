"""Restricted dashboard client. Deployment control and credentials stay on the operator side."""

from __future__ import annotations

import asyncio
import os
import re
import stat
import time
from ipaddress import IPv6Address
from pathlib import Path
from typing import Literal
from urllib.parse import urlsplit

import aiohttp
from pydantic import BaseModel, ConfigDict, Field, SecretStr, field_validator

from app import __version__
from app.core.audit.service import AuditActor, AuditService, AuditSeverity
from app.core.auth.dashboard_access import DashboardPrincipal, DashboardRole, Permission
from app.core.auth.dashboard_mode import DashboardAuthMode
from app.core.exceptions import DashboardConflictError, DashboardPermissionError, DashboardServiceUnavailableError
from app.modules.runtime.schemas import RELEASE_REPOSITORY
from app.modules.runtime.service import get_runtime_version_service
from app.updater.protocol import (
    Availability,
    Check,
    Cleanup,
    Command,
    Install,
    Policy,
    Rollback,
    Status,
    bounded_json,
    json_object,
    validate_token,
)
from app.updater.releases import canonical_version, is_newer

# A single, read-only operator mount. Never discover privileged configuration in
# the working directory, the application database or a writable data volume.
CLIENT_FILE = (
    Path("C:/ProgramData/codexLB-up/updater-client.json")
    if os.name == "nt"
    else Path("/etc/codex-lb/updater-client.json")
)
_CONFIG_LIMIT = 4096
_STATUS_LIMIT = 1_048_576
_ACTION_TIMEOUT = 6
_CHECK_TIMEOUT = 35
_DNS_LABEL = re.compile(r"[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?")


class Connection(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True, hide_input_in_errors=True)
    endpoint: str = Field(max_length=512)
    token: SecretStr = Field(min_length=32, max_length=256)

    @field_validator("token")
    @classmethod
    def header_value(cls, value: SecretStr) -> SecretStr:
        validate_token(value.get_secret_value())
        return value

    @field_validator("endpoint")
    @classmethod
    def private_origin(cls, value: str) -> str:
        url = urlsplit(value)
        host = url.hostname
        if (
            not host
            or "%" in host
            or len(host) > 253
            or url.port == 0
            or not (url.scheme == "https" or url.scheme == "http" and host in {"127.0.0.1", "::1"})
        ):
            raise ValueError("Use an HTTPS origin or an explicit loopback HTTP origin")
        if ":" in host:
            IPv6Address(host)
            host = f"[{host}]"
        elif not all(_DNS_LABEL.fullmatch(label) for label in host.split(".")):
            raise ValueError("Invalid updater hostname")
        # Require the complete authority, including brackets and any explicit
        # port, to round-trip before aiohttp receives a privileged credential.
        origin = f"{url.scheme}://{host}" + (f":{url.port}" if url.port is not None else "")
        if not value.isascii() or value.lower() != origin:
            raise ValueError("Invalid updater origin")
        return origin


def _operator_status(raw: bytearray) -> Status:
    json_object(raw)
    status = Status.model_validate_json(raw)
    version = canonical_version(status.current_version)
    latest = status.latest_version
    if (
        status.availability not in ("ready", "recovery_required")
        or status.deployment is None
        or (status.checked_at is not None and status.checked_at.tzinfo is None)
        or status.update_available != bool(latest and is_newer(latest, version))
        or (latest and status.release_url != f"https://github.com/{RELEASE_REPOSITORY}/releases/tag/v{latest}")
        or (not latest and "/tag/" in status.release_url)
        or len({point.id for point in status.points}) != len(status.points)
        or (status.active and (status.active.status != "running" or status.active.finished_at is not None))
        or any(job.status == "running" or job.finished_at is None for job in status.history)
    ):
        raise ValueError("Inconsistent updater status")
    # The dashboard renders localized outcomes and phases. Never pass free-form
    # diagnostics, command output or secrets across the browser boundary.
    return status.model_copy(
        update={
            "active": status.active.model_copy(update={"message": None}) if status.active else None,
            "history": [job.model_copy(update={"message": None}) for job in status.history],
        }
    )


async def contact(connection: Connection, command: Command | None) -> Status:
    method: Literal["GET", "PUT", "POST"] = "GET"
    suffix = ""
    body: bytes | None = None
    if command is not None:
        method = "PUT" if isinstance(command, Policy) else "POST"
        paths: dict[type[Command], str] = {
            Check: "/check",
            Policy: "/policy",
            Install: "/install",
            Rollback: "/rollback",
            Cleanup: "/cleanup",
        }
        suffix = paths[type(command)]
        body = command.model_dump_json(by_alias=True).encode()
    headers = {
        "Authorization": f"Bearer {connection.token.get_secret_value()}",
        "Content-Type": "application/json",
        "Accept-Encoding": "identity",
    }
    # aiohttp can automatically retry PUT on a lost connection, even when the
    # server already changed the schedule. A retry must be a new user action.
    attempted = False

    async def once(request: aiohttp.ClientRequest, handler: aiohttp.ClientHandlerType) -> aiohttp.ClientResponse:
        nonlocal attempted
        if attempted:
            raise ValueError("Updater did not acknowledge the request")
        attempted = True
        return await handler(request)

    total = _CHECK_TIMEOUT if isinstance(command, Check) else _ACTION_TIMEOUT
    timeout = aiohttp.ClientTimeout(total=total, sock_connect=3, sock_read=total, ceil_threshold=60)
    async with aiohttp.ClientSession(
        timeout=timeout,
        trust_env=False,
        auto_decompress=False,
        middlewares=(once,),
        cookie_jar=aiohttp.DummyCookieJar(),
    ) as session:
        async with session.request(
            method, f"{connection.endpoint}/updates{suffix}", data=body, headers=headers, allow_redirects=False
        ) as response:
            if response.status == 409:
                raise DashboardConflictError(
                    "Update state changed. Refresh the page and check the selected version or backup.",
                    code="update_conflict",
                )
            return _operator_status(await bounded_json(response, _STATUS_LIMIT))


def _connection() -> Connection | None:
    try:
        # A Kubernetes Secret is a rotating symlink. Inspect the opened file
        # rather than validating one path and then reopening a different target.
        descriptor = os.open(CLIENT_FILE, os.O_RDONLY | getattr(os, "O_NONBLOCK", 0) | getattr(os, "O_BINARY", 0))
    except FileNotFoundError:
        return None
    with os.fdopen(descriptor, "rb") as stream:
        info = os.fstat(stream.fileno())
        # The bearer token can authorize local deployment changes. A dedicated
        # read-only group can share a projected Secret with a non-root container.
        if (
            not stat.S_ISREG(info.st_mode)
            or not 0 < info.st_size <= _CONFIG_LIMIT
            or (os.name == "posix" and stat.S_IMODE(info.st_mode) & ~0o640)
        ):
            raise ValueError("Unsafe updater configuration")
        raw = stream.read(_CONFIG_LIMIT + 1)
        if len(raw) != info.st_size:
            raise ValueError("Updater configuration changed while reading")
    return Connection.model_validate(json_object(raw))


_last_refresh = float("-inf")


async def _manual(reason: Availability, refresh: bool) -> Status:
    global _last_refresh
    service = get_runtime_version_service()
    # Even a passwordless local deployment may ask for public release metadata.
    if refresh and time.monotonic() - _last_refresh >= 60:
        _last_refresh = time.monotonic()
        await service.invalidate()
    version = await service.get_version_status()
    return Status(
        current_version=version.current_version,
        latest_version=version.latest_version,
        update_available=version.update_available,
        checked_at=version.checked_at,
        availability=reason,
    )


async def update_status(principal: DashboardPrincipal, command: Command | None = None) -> Status:
    changing = command is not None and not isinstance(command, Check)
    verified = (
        principal.role == DashboardRole.ADMIN
        and principal.has(Permission.SECURITY_WRITE)
        and not principal.totp_enrollment_required
        and principal.auth_mode != DashboardAuthMode.DISABLED
        and bool(principal.user_id)
    )
    if changing and not verified:
        raise DashboardPermissionError(
            "Sign in with a dashboard account to manage updates",
            code="update_authentication_required",
        )
    try:
        connection = await asyncio.to_thread(_connection)
        if connection is None or not verified:
            if changing:
                raise DashboardConflictError("Configure the external updater first", code="updater_not_configured")
            return await _manual(
                "authentication_required" if connection else "unconfigured", isinstance(command, Check)
            )
        if changing and command:
            await AuditService.log(
                "deployment_update_requested",
                actor=AuditActor.from_principal(principal),
                severity=AuditSeverity.WARNING,
                details={"action": type(command).__name__.lower()},
            )
        status = await contact(connection, command)
    except (OSError, TimeoutError, aiohttp.ClientError, ValueError):
        if command is None:
            return await _manual("unavailable", False)
        raise DashboardServiceUnavailableError(
            "The updater did not confirm the action. Check its status before retrying.",
            code="updater_unavailable",
        ) from None
    # Version changes trigger one dashboard reload only after this server has actually restarted.
    return status.model_copy(update={"current_version": __version__})
