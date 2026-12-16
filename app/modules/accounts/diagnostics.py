"""One operator-confirmed subscription test. Never return model or error text."""

from __future__ import annotations

import asyncio
import time
from collections.abc import AsyncGenerator
from contextlib import aclosing

import aiohttp

from app.core.clients.codex import CodexTransportError
from app.core.clients.proxy import (
    HttpStreamLimits,
    ProxyResponseError,
    UpstreamProxyRouteTrace,
    override_stream_timeouts,
    stream_responses,
)
from app.core.config.settings_cache import get_settings_cache
from app.core.conversation_archive import suppress_conversation_archive
from app.core.crypto import TokenEncryptor
from app.core.errors import SYNTHETIC_TRANSPORT_FAILURE_MARKER
from app.core.openai.model_registry import (
    MODEL_SOURCE_KIND_SUBSCRIPTION,
    canonical_service_tier_value,
    get_model_registry,
)
from app.core.openai.requests import ResponsesRequest
from app.core.plan_types import account_plan_matches_allowed
from app.core.resilience.toggles import bind_resilience_toggles
from app.core.upstream_proxy import UpstreamProxyRouteError, resolve_upstream_route
from app.core.utils.sse import ParsedSseBlock, extract_sse_event_type, parse_sse_data_json
from app.db.models import Account, AccountStatus
from app.db.session import detach_session_objects, get_background_session
from app.modules.accounts.auth_manager import AuthManager
from app.modules.accounts.repository import AccountsRepository
from app.modules.accounts.schemas import AccountDiagnosticRequest, AccountDiagnosticResponse, DiagnosticOutcome
from app.modules.proxy.request_policy import service_tier_policy_from_settings
from app.modules.proxy.reserve_guard import dispatch_reserve_failure

_TIMEOUT_SECONDS = 30.0
_READ_LIMITS = HttpStreamLimits(event_bytes=64 * 1024, stream_bytes=256 * 1024)
_KNOWN_TIERS = {"default", "priority", "ultrafast", "auto", "scale", "flex"}


class DiagnosticBlockedError(Exception):
    """A local policy or account state prevents a diagnostic."""


async def _active_account(account_id: str) -> Account | None:
    # Avoid keeping a database connection checked out during the HTTP stream.
    async with get_background_session() as session:
        account = await AccountsRepository(session).get_by_id(account_id)
        if account is None or account.delete_requested_at is not None:
            return None
        if account.status != AccountStatus.ACTIVE:
            raise DiagnosticBlockedError("Choose an active account.")
        detach_session_objects(session)
        return account


async def _test_payload(account: Account, request: AccountDiagnosticRequest) -> ResponsesRequest:
    settings = await get_settings_cache().get()
    bind_resilience_toggles(settings)
    policy = service_tier_policy_from_settings(settings)
    tier = request.service_tier
    if (tier == "priority" and policy["prohibit_fast_mode"]) or (
        tier == "ultrafast" and policy["prohibit_ultrafast_mode"]
    ):
        raise DiagnosticBlockedError("This speed is disabled by the dashboard policy.")
    registry = get_model_registry()
    model = registry.get_models_with_fallback().get(request.model)
    if model is None or model.source_kind != MODEL_SOURCE_KIND_SUBSCRIPTION or not model.supported_in_api:
        raise DiagnosticBlockedError("Select a listed subscription model.")
    eligible = registry.account_ids_for_model(model.slug)
    tier_accounts = registry.account_ids_for_model_service_tier(model.slug, tier)
    allowed_plans = registry.plan_types_for_model_service_tier(model.slug, tier)
    if (
        (eligible is not None and account.id not in eligible)
        or (tier_accounts is not None and account.id not in tier_accounts)
        or (
            tier_accounts is None
            and allowed_plans is not None
            and not account_plan_matches_allowed(account.plan_type, allowed_plans)
        )
    ):
        raise DiagnosticBlockedError("The account catalog does not offer this model and speed.")
    return ResponsesRequest.model_validate(
        {
            "model": model.slug,
            "instructions": "Respond with a single period.",
            "input": ".",
            "reasoning": {"effort": "low"}
            if any(r.effort == "low" for r in model.supported_reasoning_levels)
            else None,
            "stream": True,
            "store": False,
            "service_tier": tier,
        }
    )


async def _consume(
    events: AsyncGenerator[str, None],
    result: AccountDiagnosticResponse,
    started: float,
) -> DiagnosticOutcome:
    response_id = None
    async for block in events:
        payload = parse_sse_data_json(block)
        if payload is None:
            continue
        kind = payload.get("type")
        response = payload.get("response")
        if (isinstance(block, ParsedSseBlock) and block.is_local) or payload.get(
            SYNTHETIC_TRANSPORT_FAILURE_MARKER
        ) is True:
            error = response.get("error") if isinstance(response, dict) else None
            code = error.get("code") if isinstance(error, dict) else None
            if code in ("stream_idle_timeout", "upstream_request_timeout"):
                return "timeout"
            if code == "stream_event_too_large":
                return "stream_limit"
            return "incomplete" if code == "stream_incomplete" else "transport_error"
        if (
            kind == "codex.keepalive"
            or extract_sse_event_type(block) == "codex.keepalive"
            or (isinstance(block, ParsedSseBlock) and block.is_upstream_keepalive)
        ):
            continue
        elapsed = int((time.monotonic() - started) * 1000)
        if result.first_event_ms is None:
            result.first_event_ms = elapsed
        if kind == "response.created" and result.response_created_ms is None:
            result.response_created_ms = elapsed
        if isinstance(response, dict):
            current_id = response.get("id")
            if isinstance(current_id, str) and current_id.strip():
                if response_id is not None and response_id != current_id:
                    return "failed"
                response_id = current_id
            tier = response.get("service_tier")
            if isinstance(tier, str):
                normalized = canonical_service_tier_value(tier)
                result.actual_service_tier = normalized if normalized in _KNOWN_TIERS else None
        if kind in ("response.failed", "error"):
            return "failed"
        if kind == "response.incomplete":
            return "incomplete"
        if kind == "response.completed":
            if not isinstance(response, dict) or not response_id or response.get("id") != response_id:
                return "incomplete"
            if response.get("error") is not None or response.get("status") == "failed":
                return "failed"
            return "completed" if response.get("status", "completed") == "completed" else "incomplete"
    return "incomplete"


async def diagnose_account(
    account_id: str, request: AccountDiagnosticRequest, *, encryptor: TokenEncryptor, auth_manager: AuthManager | None
) -> AccountDiagnosticResponse | None:
    started = time.monotonic()
    trace = UpstreamProxyRouteTrace()
    result = AccountDiagnosticResponse(
        outcome="incomplete", model=request.model, requested_service_tier=request.service_tier
    )
    try:
        async with asyncio.timeout(_TIMEOUT_SECONDS):
            account = await _active_account(account_id)
            if account is None:
                return None
            payload = await _test_payload(account, request)
            if auth_manager is not None:
                await auth_manager.ensure_fresh(account, force=False)
            async with get_background_session() as session:
                route = await resolve_upstream_route(
                    session, account_id=account_id, operation="responses", scope="account", encryptor=encryptor
                )
            # A pause, credential rotation or deletion can occur during refresh or route lookup.
            current = await _active_account(account_id)
            if current is None:
                return None
            if account.chatgpt_account_id and account.chatgpt_account_id != current.chatgpt_account_id:
                raise DiagnosticBlockedError("The account identity changed. Reopen the account and try again.")
            account = current
            refusal = await dispatch_reserve_failure(account)
            if refusal is not None:
                raise DiagnosticBlockedError(refusal[1])
            upstream_id = account.chatgpt_account_id
            if upstream_id and upstream_id.startswith(("email_", "local_")):
                upstream_id = None
            with (
                override_stream_timeouts(
                    connect_timeout_seconds=10, idle_timeout_seconds=10, total_timeout_seconds=_TIMEOUT_SECONDS
                ),
                suppress_conversation_archive(),
            ):
                stream = stream_responses(
                    payload,
                    {},
                    encryptor.decrypt(account.access_token_encrypted),
                    upstream_id,
                    codex_lb_account_id=account.id,
                    codex_installation_id=account.codex_installation_id,
                    route=route,
                    allow_direct_egress=route is None,
                    route_trace=trace,
                    upstream_stream_transport_override="http",
                    suppress_live_usage=True,
                    raise_for_status=True,
                    http_limits=_READ_LIMITS,
                )
                async with aclosing(stream) as events:
                    result.outcome = await _consume(events, result, started)
    except TimeoutError:
        result.outcome = "timeout"
    except UpstreamProxyRouteError:
        result.outcome = "route_error"
    except ProxyResponseError:
        result.outcome = (
            "http_error" if trace.http_status is not None and trace.http_status >= 300 else "transport_error"
        )
    except (aiohttp.ClientError, CodexTransportError):
        result.outcome = "transport_error"
    result.elapsed_ms = int((time.monotonic() - started) * 1000)
    result.http_status = trace.http_status
    return result
