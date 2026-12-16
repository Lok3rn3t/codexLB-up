"""Personal reserves are a local routing policy, independent of provider status."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Literal

from app.core import usage
from app.core.usage.refresh_policy import usage_freshness_horizon_seconds
from app.core.utils.time import naive_utc_to_epoch, to_utc_naive
from app.db.models import Account, UsageHistory
from app.modules.usage.mappers import usage_history_to_window_row

ReserveBlock = Literal["primary_reached", "secondary_reached", "primary_unavailable", "secondary_unavailable"]
ReserveWindow = Literal["primary", "secondary"]
RESERVE_REACHED = "account_usage_limit_reached"
RESERVE_UNAVAILABLE = "account_usage_limit_unavailable"


def has_reserve(account: Account) -> bool:
    # Pre-existing bridge snapshots may carry only identity and status.
    return bool(getattr(account, "reserve_primary_percent", 0) or getattr(account, "reserve_secondary_percent", 0))


def standard_windows(
    primary: UsageHistory | None, secondary: UsageHistory | None
) -> tuple[UsageHistory | None, UsageHistory | None]:
    """Weekly-only plans sometimes report their longer window in the primary slot."""
    if primary is None or not usage.is_weekly_window_minutes(primary.window_minutes):
        return primary, secondary
    if secondary is None or usage.should_use_weekly_primary(
        usage_history_to_window_row(primary), usage_history_to_window_row(secondary)
    ):
        return None, primary
    return None, secondary


def _measured(entry: UsageHistory | None, *, minutes: int, now: float) -> bool:
    if entry is None or entry.recorded_at is None or entry.used_percent is None:
        return False
    if entry.window == "monthly":
        return False
    if entry.window_minutes not in (None, minutes) or (entry.window_minutes is None and entry.reset_at is None):
        return False
    if entry.reset_at is not None and entry.reset_at <= now:
        return False
    age = now - naive_utc_to_epoch(to_utc_naive(entry.recorded_at))
    return (
        -usage.SIBLING_FETCH_MARGIN_SECONDS <= age <= usage_freshness_horizon_seconds()
        and math.isfinite(entry.used_percent)
        and entry.used_percent >= 0
    )


@dataclass(frozen=True, slots=True)
class ReserveReadings:
    """Usable percentages for routing and for previewing a prospective policy."""

    primary_used: float | None
    secondary_used: float | None

    @property
    def unavailable_windows(self) -> list[ReserveWindow]:
        unavailable: list[ReserveWindow] = []
        if self.primary_used is None:
            unavailable.append("primary")
        if self.secondary_used is None:
            unavailable.append("secondary")
        return unavailable

    def block_for(self, account: Account) -> ReserveBlock | None:
        if account.reserve_primary_percent:
            if self.primary_used is None:
                return "primary_unavailable"
            if self.primary_used >= 100 - account.reserve_primary_percent:
                return "primary_reached"
        if account.reserve_secondary_percent:
            if self.secondary_used is None:
                return "secondary_unavailable"
            if self.secondary_used >= 100 - account.reserve_secondary_percent:
                return "secondary_reached"
        return None


def reserve_readings(
    account: Account,
    primary: UsageHistory | None,
    secondary: UsageHistory | None,
    *,
    now: float,
    monthly: UsageHistory | None = None,
) -> ReserveReadings:
    primary, secondary = standard_windows(primary, secondary)
    if monthly is not None and usage.capacity_for_plan(account.plan_type, "monthly") is not None:
        if usage.newer_window_sample(primary, monthly):
            primary = None
        if usage.newer_window_sample(secondary, monthly):
            secondary = None
    if usage.newer_window_sample(primary, secondary) or not _measured(
        primary, minutes=usage.DEFAULT_WINDOW_MINUTES_PRIMARY, now=now
    ):
        primary = None
    if not _measured(secondary, minutes=usage.DEFAULT_WINDOW_MINUTES_SECONDARY, now=now):
        secondary = None
    return ReserveReadings(primary.used_percent if primary else None, secondary.used_percent if secondary else None)


def reserve_block(
    account: Account,
    primary: UsageHistory | None,
    secondary: UsageHistory | None,
    *,
    now: float,
    monthly: UsageHistory | None = None,
) -> ReserveBlock | None:
    if not has_reserve(account):
        return None
    return reserve_readings(account, primary, secondary, monthly=monthly, now=now).block_for(account)


def reserve_failure(block: ReserveBlock) -> tuple[str, str]:
    if block in ("primary_unavailable", "secondary_unavailable"):
        return RESERVE_UNAVAILABLE, "Fresh quota data is required to verify the account reserve."
    return RESERVE_REACHED, "The account has reached its configured quota reserve."
