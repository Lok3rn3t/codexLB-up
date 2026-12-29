from __future__ import annotations

from app.core.utils.time import naive_utc_to_epoch
from app.db.models import UsageHistory

_DEFAULT_ROLLING_WINDOW_SECONDS = 300 * 60
# Upstream timestamp jitter must not count as a reset.
_RESET_CONFIRMED_MIN_JUMP_SECONDS = 60


def rolling_window_seconds(entry: UsageHistory) -> int:
    # Derive the rolling cycle from the observed primary window duration so
    # the stagger tracks whatever short window upstream reports; 300 minutes
    # remains the fallback when duration metadata is missing.
    if entry.window_minutes is not None and entry.window_minutes > 0:
        return int(entry.window_minutes) * 60
    return _DEFAULT_ROLLING_WINDOW_SECONDS


def usage_reset_confirmed(*, before: UsageHistory | None, after: UsageHistory | None) -> bool:
    """Return whether consecutive samples prove a real, newly available quota window."""
    if before is None or after is None:
        return False
    if before.reset_at is None or after.reset_at is None:
        return False
    if (before.window or "primary") != (after.window or "primary"):
        return False
    if after.used_percent >= 100.0:
        return False
    reset_at_jump = after.reset_at - before.reset_at
    if reset_at_jump < _RESET_CONFIRMED_MIN_JUMP_SECONDS:
        return False
    before_observed_at = naive_utc_to_epoch(before.recorded_at)
    observed_at = naive_utc_to_epoch(after.recorded_at)
    window_started_at = after.reset_at - rolling_window_seconds(after)
    quota_recovered = after.used_percent < before.used_percent
    crossed_previous_reset = before_observed_at <= before.reset_at <= observed_at < after.reset_at
    reanchored_between_samples = (
        quota_recovered and before_observed_at <= window_started_at <= observed_at < after.reset_at
    )
    # Scheduled resets cross the previous boundary. Early resets can happen
    # when upstream restores quota and reanchors a complete window from the
    # sampling interval. A reset_at update outside that interval is not a reset.
    if not crossed_previous_reset and not reanchored_between_samples:
        return False
    return True
