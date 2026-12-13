from __future__ import annotations

import re
from collections import defaultdict
from dataclasses import dataclass, replace
from datetime import datetime
from decimal import Decimal
from fnmatch import fnmatchcase
from typing import Iterable, Mapping

from app.core.openai.models import ResponseUsage
from app.core.usage.types import UsageCostByModel, UsageCostSummary
from app.core.utils.time import to_utc_naive, utcnow


@dataclass(frozen=True)
class ModelPrice:
    input_per_1m: float
    output_per_1m: float
    cached_input_per_1m: float | None = None
    priority_multiplier: float | None = None
    priority_input_per_1m: float | None = None
    priority_output_per_1m: float | None = None
    priority_cached_input_per_1m: float | None = None
    flex_input_per_1m: float | None = None
    flex_output_per_1m: float | None = None
    flex_cached_input_per_1m: float | None = None
    long_context_threshold_tokens: float | None = None
    long_context_input_per_1m: float | None = None
    long_context_output_per_1m: float | None = None
    long_context_cached_input_per_1m: float | None = None
    priority_long_context_input_per_1m: float | None = None
    priority_long_context_output_per_1m: float | None = None
    priority_long_context_cached_input_per_1m: float | None = None
    flex_long_context_input_per_1m: float | None = None
    flex_long_context_output_per_1m: float | None = None
    flex_long_context_cached_input_per_1m: float | None = None
    ultrafast_input_per_1m: float | None = None
    ultrafast_output_per_1m: float | None = None
    ultrafast_cached_input_per_1m: float | None = None
    ultrafast_long_context_threshold_tokens: float | None = None
    ultrafast_long_context_input_per_1m: float | None = None
    ultrafast_long_context_output_per_1m: float | None = None
    ultrafast_long_context_cached_input_per_1m: float | None = None


@dataclass(frozen=True)
class UsageTokens:
    input_tokens: float
    output_tokens: float
    cached_input_tokens: float = 0.0


@dataclass(frozen=True)
class UsageCostBreakdown:
    input_usd: float | None
    cached_input_usd: float | None
    output_usd: float | None
    total_usd: float | None


@dataclass(frozen=True)
class CostItem:
    model: str
    usage: UsageTokens
    service_tier: str | None = None
    requested_at: datetime | None = None


def _as_number(value: int | float | None) -> float | None:
    if isinstance(value, (int, float)):
        return float(value)
    return None


def _normalize_usage(usage: UsageTokens | ResponseUsage | None) -> UsageTokens | None:
    if isinstance(usage, UsageTokens):
        input_tokens = _as_number(usage.input_tokens)
        output_tokens = _as_number(usage.output_tokens)
        cached_tokens = _as_number(usage.cached_input_tokens)
        if input_tokens is None or output_tokens is None:
            return None
        cached_tokens = max(0.0, min(cached_tokens or 0.0, input_tokens))
        return UsageTokens(
            input_tokens=input_tokens,
            output_tokens=output_tokens,
            cached_input_tokens=cached_tokens,
        )
    if not usage:
        return None
    input_tokens = _as_number(usage.input_tokens)
    output_tokens = _as_number(usage.output_tokens)
    if output_tokens is None and usage.output_tokens_details is not None:
        output_tokens = _as_number(usage.output_tokens_details.reasoning_tokens)
    if input_tokens is None or output_tokens is None:
        return None
    cached_tokens = 0.0
    if usage.input_tokens_details is not None:
        cached_tokens = _as_number(usage.input_tokens_details.cached_tokens) or 0.0
    cached_tokens = max(0.0, min(cached_tokens, input_tokens))
    return UsageTokens(
        input_tokens=input_tokens,
        output_tokens=output_tokens,
        cached_input_tokens=cached_tokens,
    )


# Published Standard and Fast token rates. Ultrafast eligibility is model-specific.
# https://developers.openai.com/api/docs/models/gpt-6.3-astra
_ASTRA_6_2_AND_6_3_PRICE = ModelPrice(
    input_per_1m=8.0,
    cached_input_per_1m=0.4,
    output_per_1m=40.0,
    priority_input_per_1m=16.0,
    priority_cached_input_per_1m=0.8,
    priority_output_per_1m=80.0,
    long_context_threshold_tokens=272_000,
    long_context_input_per_1m=16.0,
    long_context_cached_input_per_1m=0.8,
    long_context_output_per_1m=60.0,
    priority_long_context_input_per_1m=32.0,
    priority_long_context_cached_input_per_1m=1.6,
    priority_long_context_output_per_1m=120.0,
)


DEFAULT_PRICING_MODELS: dict[str, ModelPrice] = {
    "gpt-6.3-astra": _ASTRA_6_2_AND_6_3_PRICE,
    "gpt-6.2-astra": _ASTRA_6_2_AND_6_3_PRICE,
    "gpt-6.2-sol": ModelPrice(
        input_per_1m=2.0,
        cached_input_per_1m=0.1,
        output_per_1m=10.0,
        priority_input_per_1m=4.0,
        priority_cached_input_per_1m=0.2,
        priority_output_per_1m=20.0,
        long_context_threshold_tokens=272_000,
        long_context_input_per_1m=4.0,
        long_context_cached_input_per_1m=0.2,
        long_context_output_per_1m=15.0,
        priority_long_context_input_per_1m=8.0,
        priority_long_context_cached_input_per_1m=0.4,
        priority_long_context_output_per_1m=30.0,
    ),
    "gpt-5.6-sol": ModelPrice(
        input_per_1m=5.0,
        cached_input_per_1m=0.5,
        output_per_1m=30.0,
        priority_input_per_1m=10.0,
        priority_cached_input_per_1m=1.0,
        priority_output_per_1m=60.0,
        flex_input_per_1m=2.5,
        flex_cached_input_per_1m=0.25,
        flex_output_per_1m=15.0,
        long_context_threshold_tokens=272_000,
        long_context_input_per_1m=10.0,
        long_context_cached_input_per_1m=1.0,
        long_context_output_per_1m=45.0,
    ),
    "gpt-5.6-terra": ModelPrice(
        input_per_1m=2.0,
        cached_input_per_1m=0.2,
        output_per_1m=12.0,
        priority_input_per_1m=4.0,
        priority_cached_input_per_1m=0.4,
        priority_output_per_1m=24.0,
        flex_input_per_1m=1.0,
        flex_cached_input_per_1m=0.1,
        flex_output_per_1m=6.0,
        long_context_threshold_tokens=272_000,
        long_context_input_per_1m=4.0,
        long_context_cached_input_per_1m=0.4,
        long_context_output_per_1m=18.0,
    ),
    "gpt-5.6-luna": ModelPrice(
        input_per_1m=0.2,
        cached_input_per_1m=0.02,
        output_per_1m=1.2,
        priority_input_per_1m=0.4,
        priority_cached_input_per_1m=0.04,
        priority_output_per_1m=2.4,
        flex_input_per_1m=0.1,
        flex_cached_input_per_1m=0.01,
        flex_output_per_1m=0.6,
        long_context_threshold_tokens=272_000,
        long_context_input_per_1m=0.4,
        long_context_cached_input_per_1m=0.04,
        long_context_output_per_1m=1.8,
    ),
    "gpt-5.5": ModelPrice(
        input_per_1m=5.0,
        cached_input_per_1m=0.5,
        output_per_1m=30.0,
        flex_input_per_1m=2.5,
        flex_cached_input_per_1m=0.25,
        flex_output_per_1m=15.0,
        priority_input_per_1m=12.5,
        priority_cached_input_per_1m=1.25,
        priority_output_per_1m=75.0,
    ),
    "gpt-5.5-pro": ModelPrice(
        input_per_1m=30.0,
        output_per_1m=180.0,
        flex_input_per_1m=15.0,
        flex_output_per_1m=90.0,
    ),
    "gpt-5.4": ModelPrice(
        input_per_1m=2.5,
        cached_input_per_1m=0.25,
        output_per_1m=15.0,
        priority_input_per_1m=5.0,
        priority_cached_input_per_1m=0.5,
        priority_output_per_1m=30.0,
        flex_input_per_1m=1.25,
        flex_cached_input_per_1m=0.125,
        flex_output_per_1m=7.5,
        long_context_threshold_tokens=272_000,
        long_context_input_per_1m=5.0,
        long_context_cached_input_per_1m=0.5,
        long_context_output_per_1m=22.5,
    ),
    "gpt-5.4-mini": ModelPrice(
        input_per_1m=0.75,
        cached_input_per_1m=0.075,
        output_per_1m=4.5,
        flex_input_per_1m=0.375,
        flex_cached_input_per_1m=0.0375,
        flex_output_per_1m=2.25,
    ),
    "gpt-5.4-nano": ModelPrice(
        input_per_1m=0.20,
        cached_input_per_1m=0.02,
        output_per_1m=1.25,
        flex_input_per_1m=0.10,
        flex_cached_input_per_1m=0.01,
        flex_output_per_1m=0.625,
    ),
    "gpt-5.4-pro": ModelPrice(
        input_per_1m=30.0,
        output_per_1m=180.0,
        flex_input_per_1m=15.0,
        flex_output_per_1m=90.0,
        long_context_threshold_tokens=272_000,
        long_context_input_per_1m=60.0,
        long_context_output_per_1m=270.0,
    ),
    "gpt-5.3-codex": ModelPrice(
        input_per_1m=1.75,
        cached_input_per_1m=0.175,
        output_per_1m=14.0,
        priority_input_per_1m=3.5,
        priority_cached_input_per_1m=0.35,
        priority_output_per_1m=28.0,
    ),
    "gpt-5.3": ModelPrice(
        input_per_1m=1.75,
        cached_input_per_1m=0.175,
        output_per_1m=14.0,
    ),
    "gpt-5.3-chat-latest": ModelPrice(
        input_per_1m=1.75,
        cached_input_per_1m=0.175,
        output_per_1m=14.0,
    ),
    "gpt-5.2": ModelPrice(
        input_per_1m=1.75,
        cached_input_per_1m=0.175,
        output_per_1m=14.0,
        priority_multiplier=2.0,
        flex_input_per_1m=0.875,
        flex_cached_input_per_1m=0.0875,
        flex_output_per_1m=7.0,
    ),
    "gpt-5.2-chat-latest": ModelPrice(
        input_per_1m=1.75,
        cached_input_per_1m=0.175,
        output_per_1m=14.0,
    ),
    "gpt-5.1": ModelPrice(
        input_per_1m=1.25,
        cached_input_per_1m=0.125,
        output_per_1m=10.0,
        priority_multiplier=2.0,
        flex_input_per_1m=0.625,
        flex_cached_input_per_1m=0.0625,
        flex_output_per_1m=5.0,
    ),
    "gpt-5.1-chat-latest": ModelPrice(
        input_per_1m=1.25,
        cached_input_per_1m=0.125,
        output_per_1m=10.0,
    ),
    "gpt-5": ModelPrice(
        input_per_1m=1.25,
        cached_input_per_1m=0.125,
        output_per_1m=10.0,
        priority_multiplier=2.0,
        flex_input_per_1m=0.625,
        flex_cached_input_per_1m=0.0625,
        flex_output_per_1m=5.0,
    ),
    "gpt-5-chat-latest": ModelPrice(
        input_per_1m=1.25,
        cached_input_per_1m=0.125,
        output_per_1m=10.0,
    ),
    "gpt-5.2-codex": ModelPrice(
        input_per_1m=1.75,
        cached_input_per_1m=0.175,
        output_per_1m=14.0,
        priority_input_per_1m=3.5,
        priority_cached_input_per_1m=0.35,
        priority_output_per_1m=28.0,
    ),
    "gpt-5.1-codex-max": ModelPrice(
        input_per_1m=1.25,
        cached_input_per_1m=0.125,
        output_per_1m=10.0,
        priority_input_per_1m=2.5,
        priority_cached_input_per_1m=0.25,
        priority_output_per_1m=20.0,
    ),
    "gpt-5.1-codex-mini": ModelPrice(
        input_per_1m=0.25,
        cached_input_per_1m=0.025,
        output_per_1m=2.0,
    ),
    "gpt-5.1-codex": ModelPrice(
        input_per_1m=1.25,
        cached_input_per_1m=0.125,
        output_per_1m=10.0,
        priority_input_per_1m=2.5,
        priority_cached_input_per_1m=0.25,
        priority_output_per_1m=20.0,
    ),
    "gpt-5-codex": ModelPrice(
        input_per_1m=1.25,
        cached_input_per_1m=0.125,
        output_per_1m=10.0,
        priority_input_per_1m=2.5,
        priority_cached_input_per_1m=0.25,
        priority_output_per_1m=20.0,
    ),
    # OpenAI Images token-based pricing (per 1M tokens, USD).
    # gpt-image-2 (April 2026):
    #   text input  $5.00, image input $8.00, image cached input $2.00,
    #   image output $30.00.
    # The current ``ModelPrice`` shape carries a single input rate, so we
    # use the text-input rate as the dominant input cost (text dominates
    # the input side for typical prompts) and the image-output rate as
    # the output cost. Cached input maps to the image-cached rate.
    # The legacy gpt-image-1.5 / gpt-image-1 / gpt-image-1-mini entries
    # mirror gpt-image-2 today; they will be split out once OpenAI
    # publishes per-model deltas. Without these entries cost-based API
    # key quotas would resolve every /v1/images/* call to $0 and the
    # quota would never bite.
    "gpt-image-2": ModelPrice(
        input_per_1m=5.0,
        cached_input_per_1m=2.0,
        output_per_1m=30.0,
    ),
    "gpt-image-1.5": ModelPrice(
        input_per_1m=5.0,
        cached_input_per_1m=2.0,
        output_per_1m=30.0,
    ),
    "gpt-image-1": ModelPrice(
        input_per_1m=5.0,
        cached_input_per_1m=2.0,
        output_per_1m=30.0,
    ),
    "gpt-image-1-mini": ModelPrice(
        input_per_1m=5.0,
        cached_input_per_1m=2.0,
        output_per_1m=30.0,
    ),
}

DEFAULT_MODEL_ALIASES: dict[str, str] = {
    "gpt-6.3-astra-snapshot": "gpt-6.3-astra",
    "gpt-6.2-astra*": "gpt-6.2-astra",
    "gpt-6.2-sol*": "gpt-6.2-sol",
    "gpt-5.6": "gpt-5.6-sol",
    "gpt-5.6-sol*": "gpt-5.6-sol",
    "gpt-5.6-terra*": "gpt-5.6-terra",
    "gpt-5.6-luna*": "gpt-5.6-luna",
    "gpt-5.5-pro*": "gpt-5.5-pro",
    "gpt-5.5*": "gpt-5.5",
    "gpt-5.4-pro*": "gpt-5.4-pro",
    "gpt-5.4-mini*": "gpt-5.4-mini",
    "gpt-5.4-nano*": "gpt-5.4-nano",
    "gpt-5.4*": "gpt-5.4",
    "gpt-5.3-codex*": "gpt-5.3-codex",
    "gpt-5.3-chat-latest*": "gpt-5.3-chat-latest",
    "gpt-5.2-codex*": "gpt-5.2-codex",
    "gpt-5.2-chat-latest*": "gpt-5.2-chat-latest",
    "gpt-5.3*": "gpt-5.3",
    "gpt-5.1-chat-latest*": "gpt-5.1-chat-latest",
    "gpt-5.2*": "gpt-5.2",
    "gpt-5-chat-latest*": "gpt-5-chat-latest",
    "gpt-5.1*": "gpt-5.1",
    "gpt-5*": "gpt-5",
    "gpt-5.1-codex-max*": "gpt-5.1-codex-max",
    "gpt-5.1-codex-mini*": "gpt-5.1-codex-mini",
    "gpt-5.1-codex*": "gpt-5.1-codex",
    "gpt-5-codex*": "gpt-5-codex",
    "gpt-image-2*": "gpt-image-2",
    "gpt-image-1.5*": "gpt-image-1.5",
    "gpt-image-1-mini*": "gpt-image-1-mini",
    "gpt-image-1*": "gpt-image-1",
}


def resolve_model_alias(model: str, aliases: Mapping[str, str]) -> str | None:
    if not model:
        return None
    normalized = model.lower()
    matched: list[tuple[int, str]] = []
    for pattern, target in aliases.items():
        if fnmatchcase(normalized, pattern.lower()):
            matched.append((len(pattern), target))
    if not matched:
        return None
    return max(matched, key=lambda item: item[0])[1]


def _lookup_model_price(
    model: str,
    pricing: Mapping[str, ModelPrice] | None,
    aliases: Mapping[str, str] | None,
) -> tuple[str, ModelPrice] | None:
    if not model:
        return None
    if pricing is None:
        from app.core.usage.pricing_catalog import get_active_prices

        pricing = get_active_prices()
    aliases = aliases or DEFAULT_MODEL_ALIASES

    normalized = model.lower()
    for key, value in pricing.items():
        if key.lower() == normalized:
            return key, value

    dated = re.fullmatch(r"(.+)-\d{4}-\d{2}-\d{2}", normalized)
    if dated and dated[1] in pricing:
        return dated[1], pricing[dated[1]]

    if normalized.endswith("-snapshot"):
        family = normalized.removesuffix("-snapshot")
        if family in _ULTRAFAST_LIST_RATES and family in pricing:
            return family, pricing[family]

    alias = resolve_model_alias(normalized, aliases)
    if not alias or (alias == "gpt-5" and normalized.startswith("gpt-5.")):
        return None
    for key, value in pricing.items():
        if key.lower() == alias.lower():
            return key, value
    return None


# Published USD per million tokens (input, cached input, output).
# https://developers.openai.com/api/docs/pricing#ultrafast
_ULTRAFAST_LIST_RATES = {
    "gpt-6.2-astra": (48.0, 2.4, 240.0),
    "gpt-6.2-sol": (12.0, 0.6, 60.0),
    "gpt-6-astra": (60.0, 6.0, 300.0),
    "gpt-6.1-sol": (12.0, 0.6, 60.0),
}
_ULTRAFAST_RATE_FIELDS = (
    "ultrafast_input_per_1m",
    "ultrafast_cached_input_per_1m",
    "ultrafast_output_per_1m",
    "ultrafast_long_context_input_per_1m",
    "ultrafast_long_context_cached_input_per_1m",
    "ultrafast_long_context_output_per_1m",
)
# March 1, 2027, midnight in Los Angeles.
_ULTRAFAST_PROMO_END_UTC = datetime(2027, 3, 1, 8)


def get_pricing_for_model(
    model: str,
    pricing: Mapping[str, ModelPrice] | None = None,
    aliases: Mapping[str, str] | None = None,
    *,
    priced_at: datetime | None = None,
) -> tuple[str, ModelPrice] | None:
    resolved = _lookup_model_price(model, pricing, aliases)
    if resolved is None:
        return None
    canonical, price = resolved
    family = re.sub(r"-(?:\d{4}-\d{2}-\d{2}|snapshot)$", "", model.lower())
    rates = _ULTRAFAST_LIST_RATES.get(family)
    if rates is None:
        # A broad Standard-price wildcard is insufficient evidence of an Ultrafast rate.
        if (
            (price.ultrafast_input_per_1m is not None or price.ultrafast_long_context_input_per_1m is not None)
            and family != canonical.lower()
            and canonical.lower() != model.lower()
        ):
            price = replace(price, **{name: None for name in _ULTRAFAST_RATE_FIELDS})
        return canonical, price

    input_rate, cached_rate, output_rate = rates
    scheduled = family in ("gpt-6.2-astra", "gpt-6.2-sol")
    if scheduled and (to_utc_naive(priced_at) if priced_at is not None else utcnow()) < _ULTRAFAST_PROMO_END_UTC:
        input_rate, cached_rate, output_rate = input_rate / 2, cached_rate / 2, output_rate / 2
    # The published long-context table doubles both inputs and charges 1.5x for output.
    published = (input_rate, cached_rate, output_rate, 2 * input_rate, 2 * cached_rate, 1.5 * output_rate)
    overrides = {
        name: rate
        for name, rate in zip(_ULTRAFAST_RATE_FIELDS, published, strict=True)
        if scheduled or getattr(price, name) is None
    }
    threshold = 272_000 if scheduled else (price.ultrafast_long_context_threshold_tokens or 272_000)
    return canonical, replace(price, ultrafast_long_context_threshold_tokens=threshold, **overrides)


def _normalize_service_tier(service_tier: str | None) -> str | None:
    if service_tier is None:
        return None
    stripped = service_tier.strip().lower()
    return stripped or None


def _effective_rates(
    usage: UsageTokens,
    price: ModelPrice,
    *,
    service_tier: str | None,
) -> tuple[float, float, float] | None:
    tier = _normalize_service_tier(service_tier)
    if tier == "fast":
        tier = "priority"
    threshold = price.long_context_threshold_tokens
    if tier == "ultrafast" and price.ultrafast_long_context_threshold_tokens is not None:
        threshold = price.ultrafast_long_context_threshold_tokens
    is_long_context = threshold is not None and threshold > 0 and usage.input_tokens > threshold
    has_standard_long_context = (
        price.long_context_input_per_1m is not None and price.long_context_output_per_1m is not None
    )
    input_rate = price.input_per_1m
    cached_rate = price.cached_input_per_1m if price.cached_input_per_1m is not None else input_rate
    output_rate = price.output_per_1m

    if is_long_context and tier in ("ultrafast", "priority", "flex"):
        long_input = getattr(price, f"{tier}_long_context_input_per_1m")
        long_output = getattr(price, f"{tier}_long_context_output_per_1m")
        long_cached = getattr(price, f"{tier}_long_context_cached_input_per_1m")
        if long_input is not None and long_output is not None:
            return long_input, long_cached if long_cached is not None else long_input, long_output

    if tier == "ultrafast":
        if price.ultrafast_input_per_1m is None or price.ultrafast_output_per_1m is None:
            return None
        cached = price.ultrafast_cached_input_per_1m
        return (
            price.ultrafast_input_per_1m,
            cached if cached is not None else price.ultrafast_input_per_1m,
            price.ultrafast_output_per_1m,
        )

    if tier == "priority":
        if price.priority_input_per_1m is not None and price.priority_output_per_1m is not None:
            priority_cached = (
                price.priority_cached_input_per_1m
                if price.priority_cached_input_per_1m is not None
                else price.priority_input_per_1m
            )
            return price.priority_input_per_1m, priority_cached, price.priority_output_per_1m
        if price.priority_multiplier is not None:
            input_rate *= price.priority_multiplier
            cached_rate *= price.priority_multiplier
            output_rate *= price.priority_multiplier
            return input_rate, cached_rate, output_rate

    if tier == "flex" and price.flex_input_per_1m is not None and price.flex_output_per_1m is not None:
        input_rate = price.flex_input_per_1m
        cached_rate = price.flex_cached_input_per_1m if price.flex_cached_input_per_1m is not None else input_rate
        output_rate = price.flex_output_per_1m
        if is_long_context and has_standard_long_context:
            input_rate *= 2.0
            cached_rate *= 2.0
            output_rate *= 1.5
        return input_rate, cached_rate, output_rate

    if is_long_context and has_standard_long_context:
        assert price.long_context_input_per_1m is not None
        assert price.long_context_output_per_1m is not None
        input_rate = price.long_context_input_per_1m
        cached_rate = (
            price.long_context_cached_input_per_1m if price.long_context_cached_input_per_1m is not None else input_rate
        )
        output_rate = price.long_context_output_per_1m

    return input_rate, cached_rate, output_rate


def calculate_cost_from_usage(
    usage: UsageTokens | ResponseUsage | None,
    price: ModelPrice,
    *,
    service_tier: str | None = None,
) -> float | None:
    breakdown = calculate_cost_breakdown_from_usage(usage, price, service_tier=service_tier)
    if breakdown is None:
        return None
    return breakdown.total_usd


def calculate_cost_microdollars_from_usage(
    usage: UsageTokens | ResponseUsage | None,
    price: ModelPrice,
    *,
    service_tier: str | None = None,
) -> int | None:
    normalized = _normalize_usage(usage)
    if normalized is None:
        return None
    rates = _effective_rates(normalized, price, service_tier=service_tier)
    if rates is None:
        return None
    input_rate, cached_rate, output_rate = rates
    billable_input = max(0.0, normalized.input_tokens - normalized.cached_input_tokens)
    # USD per million tokens is also microdollars per token. Avoid a float USD roundtrip.
    return int(
        Decimal(str(billable_input)) * Decimal(str(input_rate))
        + Decimal(str(normalized.cached_input_tokens)) * Decimal(str(cached_rate))
        + Decimal(str(max(0.0, normalized.output_tokens))) * Decimal(str(output_rate))
    )


def calculate_cost_breakdown_from_usage(
    usage: UsageTokens | ResponseUsage | None,
    price: ModelPrice,
    *,
    service_tier: str | None = None,
    precision: int | None = None,
) -> UsageCostBreakdown | None:
    normalized = _normalize_usage(usage)
    if not normalized:
        return None
    billable_input = max(0.0, normalized.input_tokens - normalized.cached_input_tokens)

    rates = _effective_rates(normalized, price, service_tier=service_tier)
    if rates is None:
        return None
    input_rate, cached_rate, output_rate = rates

    input_usd = (billable_input / 1_000_000) * input_rate
    cached_input_usd = (normalized.cached_input_tokens / 1_000_000) * cached_rate
    output_usd = (normalized.output_tokens / 1_000_000) * output_rate

    if precision is not None:
        input_usd = round(input_usd, precision)
        cached_input_usd = round(cached_input_usd, precision)
        output_usd = round(output_usd, precision)

    total_usd = input_usd + cached_input_usd + output_usd

    if precision is not None:
        total_usd = round(total_usd, precision)

    return UsageCostBreakdown(
        input_usd=input_usd,
        cached_input_usd=cached_input_usd,
        output_usd=output_usd,
        total_usd=total_usd,
    )


def calculate_costs(
    items: Iterable[CostItem],
    pricing: Mapping[str, ModelPrice] | None = None,
    aliases: Mapping[str, str] | None = None,
) -> UsageCostSummary:
    if pricing is None:
        from app.core.usage.pricing_catalog import get_active_prices

        pricing = get_active_prices()
    aliases = aliases or DEFAULT_MODEL_ALIASES

    totals: dict[str, float] = defaultdict(float)
    total_usd = 0.0

    for item in items:
        model = item.model
        usage = item.usage
        resolved = get_pricing_for_model(model, pricing, aliases, priced_at=item.requested_at)
        if not resolved:
            continue
        canonical, price = resolved
        cost = calculate_cost_from_usage(usage, price, service_tier=item.service_tier)
        if cost is None:
            continue
        totals[canonical] += cost
        total_usd += cost

    by_model = [UsageCostByModel(model=model, usd=round(value, 6)) for model, value in sorted(totals.items())]
    return UsageCostSummary(
        currency="USD",
        total_usd_7d=round(total_usd, 6),
        by_model=by_model,
    )
