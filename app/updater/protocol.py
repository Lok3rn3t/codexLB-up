"""Closed set of commands and safe values shared by the dashboard and the host updater."""

from __future__ import annotations

import json
from datetime import datetime
from typing import TYPE_CHECKING, Annotated, Literal

from pydantic import AwareDatetime, ConfigDict, Field, StrictBool, field_validator

from app.modules.runtime.schemas import LATEST_RELEASE_PAGE_URL
from app.modules.shared.schemas import DashboardModel

if TYPE_CHECKING:
    from aiohttp import ClientResponse

_MAX_SAFE_INTEGER = 2**53 - 1


def validate_token(value: str) -> None:
    if not 32 <= len(value) <= 256 or not all("!" <= char <= "~" for char in value):
        raise ValueError("Invalid updater token")


def json_object(raw: bytes | bytearray) -> dict[str, object]:
    """Reject ambiguous keys before either side interprets a command or a result."""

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


async def bounded_json(response: ClientResponse, limit: int) -> bytearray:
    """Check the declared and actual response size, including streamed replies."""
    if (
        response.status != 200
        or len(response.headers.getall("Content-Type", [])) != 1
        or response.content_type != "application/json"
        or "Content-Encoding" in response.headers
        or response.content_length is not None
        and response.content_length > limit
    ):
        raise ValueError("Invalid updater response")
    data = bytearray()
    async for chunk in response.content.iter_chunked(65536):
        if len(data) + len(chunk) > limit:
            raise ValueError("Oversized updater response")
        data.extend(chunk)
    return data


Driver = Literal["compose", "docker", "portainer", "helm", "python", "uv"]
Availability = Literal["unconfigured", "authentication_required", "unavailable", "ready", "recovery_required"]
Version = Annotated[
    str,
    Field(pattern=r"^(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)(-beta\.[1-9][0-9]*)?$", max_length=64),
]
Identity = Annotated[str, Field(pattern=r"^[0-9a-f]{32}$")]
Action = Literal["install", "rollback", "cleanup"]
Phase = Literal[
    "checking",
    "preparing",
    "draining",
    "backing_up",
    "installing",
    "verifying",
    "restoring",
    "recovering",
    "cleaning",
    "complete",
    "failed",
    "recovery_required",
]
Outcome = Literal["running", "succeeded", "failed", "recovered", "recovery_required"]
Channel = Literal["stable", "beta"]


class Contract(DashboardModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class Policy(Contract):
    channel: Channel
    auto_update: bool
    schedule_utc: Annotated[str, Field(pattern=r"^([01][0-9]|2[0-3]):[0-5][0-9]$")] | None
    auto_cleanup: bool
    keep_versions: int = Field(ge=0, le=10)
    keep_backups: int = Field(ge=1, le=100)
    backup_days: int = Field(ge=1, le=365)


DEFAULT_POLICY = Policy(
    channel="stable",
    auto_update=False,
    schedule_utc=None,
    auto_cleanup=True,
    keep_versions=1,
    keep_backups=3,
    backup_days=7,
)


class Check(Contract):
    pass


class Install(Contract):
    version: Version


class Rollback(Contract):
    point_id: Identity
    confirm_data_loss: StrictBool

    @field_validator("confirm_data_loss")
    @classmethod
    def acknowledged(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Acknowledge the loss of newer data")
        return value


class Cleanup(Contract):
    confirm: StrictBool

    @field_validator("confirm")
    @classmethod
    def confirmed(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Confirm cleanup")
        return value


Command = Check | Policy | Install | Rollback | Cleanup


class Job(Contract):
    id: Identity
    action: Action
    from_version: Version
    to_version: Version | None
    phase: Phase
    status: Outcome
    started_at: AwareDatetime
    finished_at: AwareDatetime | None = None
    cleanup_incomplete: StrictBool = False
    message: str | None = Field(default=None, max_length=256)


class Point(Contract):
    id: Identity
    version: Version
    created_at: AwareDatetime
    size_bytes: int = Field(ge=0, le=_MAX_SAFE_INTEGER)
    can_rollback: bool


class Status(Contract):
    current_version: str = Field(min_length=1, max_length=64)
    latest_version: Version | None = None
    update_available: bool = False
    release_url: str = Field(
        default=LATEST_RELEASE_PAGE_URL,
        max_length=128,
        pattern=(
            r"^https://github\.com/Lok3rn3t/codexLB-up/releases"
            r"(/latest|/tag/v[0-9]+\.[0-9]+\.[0-9]+(-beta\.[1-9][0-9]*)?)?$"
        ),
    )
    checked_at: datetime | None = None
    availability: Availability
    deployment: Driver | None = None
    policy: Policy = DEFAULT_POLICY
    storage_bytes: int = Field(default=0, ge=0, le=_MAX_SAFE_INTEGER)
    active: Job | None = None
    history: list[Job] = Field(default_factory=list, max_length=50)
    points: list[Point] = Field(default_factory=list)
