from datetime import timedelta

import pytest

from app.core.usage.refresh_policy import usage_freshness_horizon_seconds
from app.core.utils.time import naive_utc_to_epoch, utcnow
from app.db.models import Account, UsageHistory
from app.modules.usage.reserves import reserve_block

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("used", "window_minutes", "age", "reset_in", "expected"),
    [
        (84.99, 10080, 0, 200, None),
        (85, 10080, 0, 200, "secondary_reached"),
        (95, 10080, 0, 200, "secondary_reached"),
        (0, 300, 0, 200, "secondary_unavailable"),
        (0, 0, 0, 200, "secondary_unavailable"),
        (0, None, 0, None, "secondary_unavailable"),
        (0, 10080, 0, 0, "secondary_unavailable"),
        (0, 10080, usage_freshness_horizon_seconds() + 1, 300, "secondary_unavailable"),
        (0, 10080, -100, 300, "secondary_unavailable"),
        (float("nan"), 10080, 0, 200, "secondary_unavailable"),
    ],
)
def test_weekly_quota_reserve_requires_measured_capacity(used, window_minutes, age, reset_in, expected):
    now = utcnow()
    account = Account(reserve_secondary_percent=15)
    entry = UsageHistory(
        used_percent=used,
        recorded_at=now - timedelta(seconds=age),
        window_minutes=window_minutes,
        reset_at=naive_utc_to_epoch(now) + reset_in if reset_in is not None else None,
    )
    assert reserve_block(account, None, entry, now=naive_utc_to_epoch(now)) == expected


def test_weekly_only_plan_and_independent_short_reserve():
    now = utcnow()
    epoch = naive_utc_to_epoch(now)
    weekly = UsageHistory(used_percent=85, recorded_at=now, window_minutes=10080, reset_at=epoch + 600)
    short = UsageHistory(used_percent=75, recorded_at=now, window_minutes=300, reset_at=epoch + 100)
    account = Account()
    assert reserve_block(account, None, None, now=epoch) is None
    account.reserve_secondary_percent = 15
    assert reserve_block(account, weekly, None, now=epoch) == "secondary_reached"
    account.reserve_primary_percent = 25
    assert reserve_block(account, weekly, None, now=epoch) == "primary_unavailable"
    assert reserve_block(account, short, weekly, now=epoch) == "primary_reached"
    account.reserve_primary_percent = 24
    assert reserve_block(account, short, weekly, now=epoch) == "secondary_reached"
    account.reserve_secondary_percent = 0
    assert reserve_block(account, short, None, now=epoch) is None
    account.reserve_primary_percent = 100
    short.used_percent = 0
    assert reserve_block(account, short, None, now=epoch) == "primary_reached"


def test_short_reserve_cannot_rely_on_a_superseded_window():
    now = utcnow()
    epoch = naive_utc_to_epoch(now)
    account = Account(reserve_primary_percent=10)
    short = UsageHistory(used_percent=0, window_minutes=300, recorded_at=now - timedelta(seconds=12))
    weekly = UsageHistory(used_percent=0, window_minutes=10080, recorded_at=now)
    assert reserve_block(account, short, weekly, now=epoch) == "primary_unavailable"
    short.recorded_at = now - timedelta(milliseconds=400)
    assert reserve_block(account, short, weekly, now=epoch) is None
