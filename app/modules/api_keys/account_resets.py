from __future__ import annotations

from collections.abc import Sequence
from datetime import datetime, timedelta, timezone

from sqlalchemy import case, select, tuple_, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.core.usage.reset_evidence import usage_reset_confirmed
from app.db.models import ApiKey, ApiKeyAccountAssignment, ApiKeyLimit, LimitWindow, UsageHistory

_RULE_WINDOWS = {
    300: (LimitWindow.FIVE_HOURS,),
    1440: (LimitWindow.DAILY,),
    10080: (LimitWindow.WEEKLY, LimitWindow.SEVEN_DAYS),
    43200: (LimitWindow.MONTHLY,),
}
_RESET_JITTER = timedelta(seconds=5)


async def sync_account_limit_resets(session: AsyncSession, entries: Sequence[UsageHistory]) -> bool:
    """Apply confirmed quota transitions in the same transaction as the observations."""
    candidates = [
        entry
        for entry in entries
        if (entry.window or "primary") in ("primary", "secondary", "monthly")
        and entry.window_minutes in _RULE_WINDOWS
        and entry.reset_at is not None
    ]
    if not candidates:
        return False

    account_id = candidates[0].account_id
    other_assignment = aliased(ApiKeyAccountAssignment)
    eligible_keys = (
        select(ApiKey.id)
        .join(ApiKeyAccountAssignment, ApiKey.id == ApiKeyAccountAssignment.api_key_id)
        .where(
            ApiKey.sync_account_limit_resets.is_(True),
            ApiKey.account_assignment_scope_enabled.is_(True),
            ApiKeyAccountAssignment.account_id == account_id,
            ~select(other_assignment.api_key_id)
            .where(
                other_assignment.api_key_id == ApiKey.id,
                other_assignment.account_id != account_id,
            )
            .exists(),
        )
    )
    # Flush the current observation first, acquiring the SQLite writer slot before
    # reading the preceding sample. Unlinked accounts only pay the indexed lookup.
    await session.flush()
    if await session.scalar(eligible_keys.limit(1)) is None:
        return False

    changed = False
    for after in candidates:
        slot = after.window or "primary"
        slot_filter = UsageHistory.window == slot
        if slot == "primary":
            slot_filter = slot_filter | UsageHistory.window.is_(None)
        before = await session.scalar(
            select(UsageHistory)
            .where(UsageHistory.account_id == account_id, slot_filter, UsageHistory.id != after.id)
            .order_by(UsageHistory.recorded_at.desc(), UsageHistory.id.desc())
            .limit(1)
        )
        if (
            before is None
            or before.recorded_at > after.recorded_at
            or before.window_minutes != after.window_minutes
            or not usage_reset_confirmed(before=before, after=after)
        ):
            continue
        assert after.reset_at is not None and after.window_minutes is not None
        deadline = datetime.fromtimestamp(after.reset_at, tz=timezone.utc).replace(tzinfo=None)
        window_start = deadline - timedelta(minutes=after.window_minutes)
        # The rule boundary is updated whenever the policy/assignment changes.
        # The guarded update also serializes concurrent observations of one reset.
        # If local expiry or a manual reset already started a later window, keep
        # that window's consumption and reservation generation.
        eligible_limits = select(ApiKeyLimit.id, ApiKeyLimit.account_reset_sync_after).where(
            ApiKeyLimit.api_key_id.in_(eligible_keys),
            ApiKeyLimit.limit_window.in_(_RULE_WINDOWS[after.window_minutes]),
            ApiKeyLimit.account_reset_sync_after < window_start - _RESET_JITTER,
        )
        # Compare the observed per-rule boundary too, so a concurrent scope edit
        # cannot apply an old account's reset to the newly assigned account.
        local_window_is_older = ApiKeyLimit.reset_at < deadline - _RESET_JITTER
        for _ in range(2):
            targets = (await session.execute(eligible_limits)).tuples().all()
            if not targets:
                break
            result = await session.execute(
                update(ApiKeyLimit)
                .where(tuple_(ApiKeyLimit.id, ApiKeyLimit.account_reset_sync_after).in_(targets))
                .values(
                    account_reset_sync_after=window_start,
                    current_value=case((local_window_is_older, 0), else_=ApiKeyLimit.current_value),
                    reset_at=case((local_window_is_older, deadline), else_=ApiKeyLimit.reset_at),
                )
                .returning(ApiKeyLimit.id)
            )
            updated_ids = result.scalars().all()
            changed = bool(updated_ids) or changed
            if len(updated_ids) == len(targets):
                break
    return changed
