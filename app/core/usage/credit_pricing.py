"""Local API-key budgets using the published purchased-credit rate card."""

from __future__ import annotations

import re
from datetime import datetime

from app.core.utils.time import to_utc_naive, utcnow

# Two decimal places in credits per million tokens require 10^-8 credit
# storage units. Never round individual requests to whole credits.
CREDIT_SCALE = 100_000_000
MAX_CREDIT_UNITS = 2**63 - 1
MAX_CREDIT_LIMIT = MAX_CREDIT_UNITS // CREDIT_SCALE

# Midnight in Los Angeles on March 1, 2027.
CREDIT_PROMO_END_UTC = datetime(2027, 3, 1, 8)

# Standard text rates verified on 2026-12-13.
# https://learn.chatgpt.com/docs/pricing#token-rates
# Tuples contain storage units PER TOKEN: uncached input, cached input, output.
# Keep this independent of the USD catalog: promotional credit rates and
# subscription usage do not necessarily follow API dollar prices.
_CREDIT_RATES: dict[str, tuple[int, int, int]] = {
    "gpt-6.3-astra": (20_000, 1_000, 100_000),
    "gpt-6.2-astra": (20_000, 1_000, 100_000),
    "gpt-6.2-sol": (5_000, 250, 25_000),
    "gpt-6-astra": (25_000, 2_500, 125_000),
    "gpt-6.1-sol": (5_000, 250, 25_000),
    "gpt-6.1-terra": (2_500, 125, 12_500),
    "gpt-6-sol": (5_000, 500, 25_000),
    "gpt-6-luna": (250, 25, 1_250),
    "gpt-5.6-sol": (12_500, 1_250, 75_000),
    "daybreak-blue-latest": (12_500, 1_250, 75_000),
    "gpt-daybreak-blue-latest": (12_500, 1_250, 75_000),
    "daybreak-red-latest": (31_250, 3_125, 187_500),
    "gpt-daybreak-red-latest": (31_250, 3_125, 187_500),
    "gpt-5.6-terra": (5_000, 500, 30_000),
    "gpt-5.6-luna": (500, 50, 3_000),
}


class CreditPricingUnavailable(ValueError):
    """A credit-limited request cannot be priced from the published rate card."""


def credit_units_for_usage(
    model: str | None,
    *,
    input_tokens: int,
    output_tokens: int,
    cached_input_tokens: int = 0,
    service_tier: str | None = None,
    priced_at: datetime | None = None,
) -> int:
    family = re.sub(r"-(?:\d{4}-\d{2}-\d{2}|snapshot)$", "", (model or "").strip().lower())
    rates = _CREDIT_RATES.get(family)
    if rates is None:
        raise CreditPricingUnavailable("No published Codex credit rate for the requested model")
    tier = (service_tier or "default").strip().lower()
    if tier in {"auto", "default"}:
        multiplier = 1
    elif tier in {"fast", "priority"}:
        multiplier = 2
    elif tier == "ultrafast" and family in {"gpt-6.2-astra", "gpt-6.2-sol"}:
        when = to_utc_naive(priced_at) if priced_at is not None else utcnow()
        multiplier = 3 if when < CREDIT_PROMO_END_UTC else 6
    elif tier == "ultrafast" and family in {"gpt-6-astra", "gpt-6.1-sol"}:
        multiplier = 6
    else:
        raise CreditPricingUnavailable("No published Codex credit rate for the requested service tier")
    input_tokens = max(0, input_tokens)
    output_tokens = max(0, output_tokens)
    cached_input_tokens = max(0, min(cached_input_tokens, input_tokens))
    input_rate, cached_rate, output_rate = rates
    charge = multiplier * (
        (input_tokens - cached_input_tokens) * input_rate
        + cached_input_tokens * cached_rate
        + output_tokens * output_rate
    )
    return min(charge, MAX_CREDIT_UNITS)


def format_credit_units(value: int) -> str:
    """Represent fixed-point counters exactly, including a one-unit remainder."""
    whole, fraction = divmod(max(0, value), CREDIT_SCALE)
    return f"{whole}.{fraction:08d}".rstrip("0").rstrip(".")
