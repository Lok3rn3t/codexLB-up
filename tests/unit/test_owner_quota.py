"""Subscription refusals are short-lived, account-local evidence."""

from __future__ import annotations

import pytest

from app.core.balancer import AccountState, pool_usage_exhaustion
from app.db.models import AccountStatus
from app.modules.proxy.owner_quota import subscription_refusal

_NOW = 1_800_000_000


@pytest.mark.parametrize(
    ("code", "message"),
    [
        ("usage_limit_reached", "The selected model is at capacity."),
        ("rate_limit_exceeded", "Too many requests"),
        ("usage_not_included", "Not included in plan"),
        ("invalid_api_key", "Authentication required"),
        ("upstream_error", "Usage limit reached"),
    ],
)
def test_non_subscription_errors_never_count_as_pool_evidence(code, message):
    assert subscription_refusal("a", code, {"message": message, "resets_in_seconds": 120}, now=_NOW) is None


@pytest.mark.parametrize("code", ["usage_limit_reached", "quota_exceeded", "insufficient_quota"])
def test_an_unknown_reset_has_no_estimated_deadline_and_expires(code):
    refusal = subscription_refusal("a", code, {"resets_in_seconds": -1}, now=_NOW)
    assert refusal is not None
    states = [AccountState("a", AccountStatus.ACTIVE)]
    result = pool_usage_exhaustion(states, current=_NOW + 1, rejections=[refusal])
    assert result is not None and result.error_code == "usage_limit_reached" and result.resets_at is None
    assert pool_usage_exhaustion(states, current=_NOW + 60, rejections=[refusal]) is None


def test_account_reset_is_frozen_before_failover_and_cannot_cover_another_candidate():
    first = subscription_refusal("a", "usage_limit_reached", {"resets_in_seconds": 60}, now=_NOW)
    other = subscription_refusal("b", "insufficient_quota", {"resets_at": _NOW + 89.75}, now=_NOW + 20)
    assert first and other
    owner = AccountState("a", AccountStatus.ACTIVE)
    peer = AccountState("b", AccountStatus.ACTIVE)
    assert pool_usage_exhaustion([owner, peer], current=_NOW + 20, rejections=[first, first]) is None
    assert pool_usage_exhaustion([owner, peer], current=_NOW + 60, rejections=[first, other]) is None
    result = pool_usage_exhaustion([owner, peer], current=_NOW + 20, rejections=[first, other])
    assert result and result.resets_at == _NOW + 60
    owner.priority_secondary_used_percent = 100
    owner.secondary_reset_at = _NOW + 180
    result = pool_usage_exhaustion([owner, peer], current=_NOW + 20, rejections=[first, other])
    assert result and result.resets_at == _NOW + 90
    assert pool_usage_exhaustion([peer], current=_NOW + 90, rejections=[first, other]) is None
