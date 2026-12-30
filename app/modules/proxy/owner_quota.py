"""Observe quota on a reused transport without dispatching a request."""

from __future__ import annotations

from collections.abc import Collection, Mapping

from app.core.balancer import USAGE_LIMIT_REACHED, pool_usage_exhaustion
from app.core.balancer.logic import freeze_reset_deadline
from app.core.balancer.types import UpstreamError, UpstreamQuotaRejection
from app.core.clients.proxy import ProxyResponseError, _is_native_codex_request
from app.core.errors import openai_error
from app.db.models import AccountStatus
from app.modules.proxy._load_balancer.opportunistic_admission import _observe_selection_states
from app.modules.proxy.helpers import is_upstream_model_capacity_error
from app.modules.proxy.load_balancer import AccountSelection, LoadBalancer, _build_states

SUBSCRIPTION_QUOTA_CODES = frozenset({USAGE_LIMIT_REACHED, "insufficient_quota", "quota_exceeded"})


def native_codex_quota_request(headers: Mapping[str, str]) -> bool:
    return _is_native_codex_request(headers) and not any(key.lower().startswith("x-stainless-") for key in headers)


def codex_context_required() -> ProxyResponseError:
    """A 5xx would tell Codex to resend the same unverifiable turn."""
    return ProxyResponseError(
        400,
        openai_error(
            "previous_response_owner_unavailable",
            "This turn needs the original account. Wait for it to recover or resend the full conversation "
            "with the previous answer and completed tool results. Do not rerun completed tools.",
            error_type="invalid_request_error",
        ),
    )


def subscription_refusal(
    account_id: str, code: str, error: UpstreamError, *, now: float
) -> UpstreamQuotaRejection | None:
    """Keep only explicit subscription limits. Burst and model capacity have separate recovery rules."""
    message = error.get("message")
    if message is not None and not isinstance(message, str):
        return None
    if code not in SUBSCRIPTION_QUOTA_CODES or is_upstream_model_capacity_error(message):
        return None
    deadline = freeze_reset_deadline(error, now=now)
    return UpstreamQuotaRejection(account_id, deadline, observed_at=now)


async def observe_owner_pool_exhaustion(
    balancer: LoadBalancer,
    *,
    owner_id: str,
    model: str | None,
    service_tier: str | None,
    account_ids: Collection[str] | None,
    require_security_work_authorized: bool,
    rejections: Collection[UpstreamQuotaRejection] = (),
) -> AccountSelection | None:
    """Check a scoped pool without selecting, leasing or moving an account."""
    inputs = await balancer._load_selection_inputs(model=model, service_tier=service_tier, account_ids=account_ids)
    if inputs.error_code or inputs.ignore_standard_quota_status or inputs.reserve_blocks:
        return None
    states, accounts = _observe_selection_states(
        balancer, inputs, build_states=_build_states, routing_tunables=balancer.current_routing_tunables(), model=model
    )
    if require_security_work_authorized:
        states = [state for state in states if accounts[state.account_id].security_work_authorized]
    if not any(
        state.account_id == owner_id
        and not state.blocks_routing
        and state.status != AccountStatus.PAUSED
        and not state.ignore_standard_quota
        for state in states
    ):
        return None
    exhausted = pool_usage_exhaustion(states, current=balancer._clock.time(), rejections=rejections)
    if exhausted is None:
        return None
    return AccountSelection(
        account=None,
        error_message=exhausted.error_message,
        error_code=USAGE_LIMIT_REACHED,
        resets_at=exhausted.resets_at,
        exhausted_owner_id=owner_id,
    )
