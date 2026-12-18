from __future__ import annotations

from datetime import timedelta
from unittest.mock import AsyncMock, Mock

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import TokenEncryptor
from app.core.utils.time import utcnow
from app.db.models import (
    Account,
    AccountProxyBinding,
    AccountStatus,
    ApiKey,
    ApiKeyLimit,
    ApiKeyUsageReservation,
    DashboardSettings,
    LimitType,
    LimitWindow,
    ProxyEndpoint,
    ProxyPool,
    ProxyPoolMember,
    RequestLog,
)
from app.db.session import SessionLocal
from app.modules.quota_planner import warmup
from app.modules.quota_planner.logic import PlannerSettings
from app.modules.quota_planner.repository import QuotaPlannerRepository

pytestmark = pytest.mark.integration


async def _prepare_probe(session: AsyncSession, *, bound: bool, strict: bool, usable: bool) -> Account:
    encryptor = TokenEncryptor()
    account = Account(
        id="local-account",
        chatgpt_account_id="upstream-account",
        email="planner@example.test",
        plan_type="plus",
        access_token_encrypted=encryptor.encrypt("access"),
        refresh_token_encrypted=encryptor.encrypt("refresh"),
        id_token_encrypted=encryptor.encrypt("id"),
        last_refresh=utcnow(),
        status=AccountStatus.ACTIVE,
    )
    session.add(account)
    for name in ("default", "bound"):
        pool = ProxyPool(id=name, name=name)
        if name == "default" or usable:
            for i in range(2):
                endpoint = ProxyEndpoint(
                    id=f"{name}-{i}", name=f"{name}-{i}", scheme="https", host="127.0.0.1", port=8100 + i
                )
                pool.members.append(ProxyPoolMember(endpoint=endpoint, sort_order=i))
        session.add(pool)
    await session.flush()
    if bound:
        session.add(AccountProxyBinding(account_id=account.id, pool_id="bound"))
    await session.merge(
        DashboardSettings(
            id=1,
            upstream_proxy_routing_enabled=strict,
            upstream_proxy_default_pool_id="default" if bound or usable else None,
        )
    )
    await QuotaPlannerRepository(session).upsert_settings(
        PlannerSettings(mode="auto", allow_synthetic_traffic=True, dry_run=False, max_warmup_credits_per_day=1)
    )
    return account


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("bound", "strict", "mode", "pool"),
    [
        (False, False, "direct", None),
        (False, True, "default_pool", "default"),
        (True, False, "account_bound", "bound"),
        (True, True, "account_bound", "bound"),
    ],
)
async def test_quota_warmup_uses_account_route_and_local_identity(monkeypatch, db_setup, bound, strict, mode, pool):
    async def stream(*args, route, route_trace, **kwargs):
        if route is None:
            route_trace.record_direct()
        else:
            assert route.endpoint_id == f"{pool}-0"
            route_trace.record(route=route.with_endpoint(route.fallbacks[0], ()), fallback_used=True)
        yield 'data: {"type":"response.completed","response":{"usage":{"input_tokens":3,"output_tokens":1}}}\n\n'

    send = Mock(side_effect=stream)
    monkeypatch.setattr(warmup, "stream_responses", send)
    monkeypatch.setattr(warmup.UsageUpdater, "refresh_accounts", AsyncMock())
    async with SessionLocal() as session:
        account = await _prepare_probe(session, bound=bound, strict=strict, usable=True)
        result = await warmup.QuotaWarmupService(session).warm_now(account_id=account.id, force_probe=True)
        log = (await session.scalars(select(RequestLog).where(RequestLog.request_id == result.request_id))).one()

    assert result.status == "executed"
    send.assert_called_once()
    assert send.call_args.args[3] == account.chatgpt_account_id
    assert send.call_args.kwargs["codex_lb_account_id"] == account.id
    assert send.call_args.kwargs["allow_direct_egress"] is (pool is None)
    assert send.call_args.kwargs["suppress_live_usage"] is True
    assert log.upstream_proxy_route_mode == mode
    assert log.upstream_proxy_pool_id == pool
    assert log.upstream_proxy_endpoint_id == (f"{pool}-1" if pool else None)
    assert log.upstream_proxy_fallback_used is (True if pool else None)
    assert log.upstream_proxy_fail_closed_reason is None
    assert (log.input_tokens, log.output_tokens) == (3, 1)


@pytest.mark.asyncio
async def test_quota_warmup_connection_failure_logs_selected_route_without_guessing_fallback(monkeypatch, db_setup):
    send = Mock(side_effect=ConnectionError("proxy unavailable"))
    refresh = AsyncMock()
    monkeypatch.setattr(warmup, "stream_responses", send)
    monkeypatch.setattr(warmup.UsageUpdater, "refresh_accounts", refresh)
    async with SessionLocal() as session:
        account = await _prepare_probe(session, bound=True, strict=True, usable=True)
        result = await warmup.QuotaWarmupService(session).warm_now(account_id=account.id, force_probe=True)
        log = (await session.scalars(select(RequestLog).where(RequestLog.request_id == result.request_id))).one()

    send.assert_called_once()
    refresh.assert_not_called()
    assert result.status == "failed"
    assert log.upstream_proxy_route_mode == "account_bound"
    assert log.upstream_proxy_pool_id == "bound"
    assert log.upstream_proxy_endpoint_id == "bound-0"
    assert log.upstream_proxy_fallback_used is None
    assert log.upstream_proxy_fail_closed_reason is None


@pytest.mark.asyncio
@pytest.mark.parametrize(
    ("bound", "reason"), [(True, "pool_has_no_active_endpoints"), (False, "default_pool_unconfigured")]
)
async def test_quota_warmup_missing_required_route_fails_without_egress_or_charge(monkeypatch, db_setup, bound, reason):
    send = Mock(side_effect=AssertionError("probe must not be sent"))
    refresh = AsyncMock()
    monkeypatch.setattr(warmup, "stream_responses", send)
    monkeypatch.setattr(warmup.UsageUpdater, "refresh_accounts", refresh)
    async with SessionLocal() as session:
        account = await _prepare_probe(session, bound=bound, strict=True, usable=False)
        key = ApiKey(id="planner-key", name="planner", key_hash="test", key_prefix="test")
        key.limits.append(
            ApiKeyLimit(
                limit_type=LimitType.TOTAL_TOKENS,
                limit_window=LimitWindow.DAILY,
                max_value=500,
                reset_at=utcnow() + timedelta(days=1),
            )
        )
        session.add(key)
        await session.commit()
        result = await warmup.QuotaWarmupService(session).warm_now(
            account_id=account.id, api_key_id=key.id, force_probe=True
        )
    async with SessionLocal() as session:
        log = (await session.scalars(select(RequestLog).where(RequestLog.request_id == result.request_id))).one()
        reservation = (await session.scalars(select(ApiKeyUsageReservation))).one()
        used = await session.scalar(select(ApiKeyLimit.current_value))

    send.assert_not_called()
    refresh.assert_not_called()
    assert result.status == "failed"
    assert log.upstream_proxy_fail_closed_reason == reason
    assert log.upstream_proxy_pool_id == ("bound" if bound else None)
    assert log.upstream_proxy_endpoint_id is None
    assert reservation.status == "failed"
    assert (reservation.input_tokens, reservation.output_tokens, used) == (0, 0, 0)
