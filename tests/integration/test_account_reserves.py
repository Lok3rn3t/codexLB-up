from __future__ import annotations

import time
from datetime import timedelta

import pytest

from app.core.crypto import TokenEncryptor
from app.core.utils.time import naive_utc_to_epoch, utcnow
from app.db.models import Account, AccountStatus, StickySessionKind
from app.db.session import SessionLocal
from app.dependencies import get_proxy_service_for_app
from app.modules.proxy._load_balancer.types import RuntimeState
from app.modules.proxy.account_cache import get_account_selection_cache, get_routing_availability_cache
from app.modules.proxy.reserve_guard import dispatch_reserve_failure
from app.modules.proxy.sticky_repository import StickySessionsRepository
from app.modules.proxy.work_admission import WorkAdmissionController
from app.modules.usage.repository import UsageRepository
from app.modules.usage.reserves import RESERVE_REACHED, RESERVE_UNAVAILABLE

pytestmark = [pytest.mark.integration, pytest.mark.asyncio]


async def _account(account_id: str) -> Account:
    encryptor = TokenEncryptor()
    async with SessionLocal() as session:
        account = Account(
            id=account_id,
            email=f"{account_id}@example.invalid",
            plan_type="plus",
            access_token_encrypted=encryptor.encrypt("access"),
            refresh_token_encrypted=encryptor.encrypt("refresh"),
            id_token_encrypted=encryptor.encrypt("id"),
            last_refresh=utcnow(),
            status=AccountStatus.ACTIVE,
        )
        session.add(account)
        await session.commit()
        return account


async def _weekly(account_id: str, used: float, *, age: int = 0) -> None:
    now = utcnow()
    async with SessionLocal() as session:
        await UsageRepository(session).add_entry(
            account_id=account_id,
            used_percent=used,
            window="secondary",
            reset_at=naive_utc_to_epoch(now) + 86400,
            window_minutes=10080,
            recorded_at=now - timedelta(seconds=age),
        )


async def test_preferences_are_partial_validated_and_independent_of_status(async_client, app_instance):
    account = await _account("reserve")
    await _weekly(account.id, 85)
    path = "/api/accounts/reserve"

    async def summary():
        response = await async_client.get("/api/accounts")
        assert response.status_code == 200
        return response.json()["accounts"][0]

    initial = await summary()
    assert initial["subscriptionExpiresOn"] is None
    assert initial["reservePrimaryPercent"] == initial["reserveSecondaryPercent"] == 0
    assert initial["reserveUnavailableWindows"] == ["primary"]
    assert initial["routingBlock"] is None
    balancer = get_proxy_service_for_app(app_instance)._load_balancer
    assert (await balancer.select_account()).account is not None
    generation = get_account_selection_cache().generation
    patch = {"subscriptionExpiresOn": "2024-02-29", "reserveSecondaryPercent": 15, "securityWorkAuthorized": True}
    assert (await async_client.patch(path, json=patch)).status_code == 200
    assert get_account_selection_cache().generation > generation
    data = await summary()
    assert data["subscriptionExpiresOn"] == "2024-02-29"
    assert data["reserveSecondaryPercent"] == 15 and data["securityWorkAuthorized"]
    assert data["configuredStatus"] == data["status"] == "active"
    assert data["routingBlock"] == "reserve" and data["reserveBlock"] == "secondary_reached"
    assert (await balancer.select_account()).error_code == RESERVE_REACHED
    for bad in (-1, 101, 1.5, "10", True, None):
        assert (await async_client.patch(path, json={"reserveSecondaryPercent": bad})).status_code in {400, 422}
    for date in ("2025-02-29", "2026-10-01T00:00:00Z", "20261001", 0, ""):
        assert (await async_client.patch(path, json={"subscriptionExpiresOn": date})).status_code in {400, 422}
    assert (await async_client.patch(path, json={"subscriptionExpiresOn": None})).status_code == 200
    data = await summary()
    assert data["subscriptionExpiresOn"] is None and data["reserveSecondaryPercent"] == 15
    assert (await async_client.patch(path, json={"reserveSecondaryPercent": 0})).status_code == 200
    assert (await summary())["securityWorkAuthorized"] is True
    assert (await balancer.select_account()).account is not None
    assert (await async_client.patch(path, json={"subscriptionExpiresOn": "2020-01-01"})).status_code == 200
    assert (await balancer.select_account()).account is not None
    async with SessionLocal() as session:
        current = await session.get(Account, account.id)
        assert current is not None and current.status == AccountStatus.ACTIVE
        assert current.access_token_encrypted == account.access_token_encrypted


async def test_reserve_preview_distinguishes_historical_usage_from_live_capacity(async_client):
    account = await _account("history")
    await _weekly(account.id, 20, age=600)
    summary = (await async_client.get("/api/accounts")).json()["accounts"][0]
    assert summary["usage"]["secondaryRemainingPercent"] == 80
    assert summary["reserveUnavailableWindows"] == ["primary", "secondary"]
    assert summary["routingBlock"] is None
    response = await async_client.patch("/api/accounts/history", json={"reserveSecondaryPercent": 15})
    assert response.status_code == 200
    summary = (await async_client.get("/api/accounts")).json()["accounts"][0]
    assert summary["reserveBlock"] == "secondary_unavailable"
    await _weekly(account.id, 20)
    summary = (await async_client.get("/api/accounts")).json()["accounts"][0]
    assert summary["reserveUnavailableWindows"] == ["primary"]
    assert summary["reserveBlock"] is None


async def test_dashboard_distinguishes_cooldown_from_temporary_deprioritization(async_client, app_instance):
    account = await _account("local")
    balancer = get_proxy_service_for_app(app_instance)._load_balancer
    now = time.time()
    state = RuntimeState(cooldown_until=now + 30, overload_backoff_until=now + 45, burst_backoff_until=now + 60)
    balancer._runtime[account.id] = state
    data = (await async_client.get("/api/accounts")).json()["accounts"][0]
    assert data["routingBlock"] == "cooldown" and data["status"] == "active"
    assert data["routingBlockedUntil"] < data["routingDeprioritizedUntil"]
    assert data["routingDeprioritizedReason"] == "burst"
    state.cooldown_until = now - 10
    data = (await async_client.get("/api/accounts")).json()["accounts"][0]
    assert data["routingBlock"] is None and data["routingDeprioritizedUntil"] is not None
    state.burst_backoff_until = state.overload_backoff_until = now - 10
    data = (await async_client.get("/api/accounts")).json()["accounts"][0]
    assert data["routingBlock"] is None and data["routingDeprioritizedUntil"] is None
    state.cooldown_until = None
    state.error_count, state.last_error_at = 4, now
    data = (await async_client.get("/api/accounts")).json()["accounts"][0]
    assert data["routingBlock"] is None and data["routingDeprioritizedReason"] == "errors"


async def test_reserve_respects_soft_affinity_and_hard_owner_without_mutating_status(async_client, app_instance):
    first = await _account("protected")
    await _account("other")
    await _weekly(first.id, 85, age=5)
    async with SessionLocal() as session:
        sticky = StickySessionsRepository(session)
        for kind in (StickySessionKind.CODEX_SESSION, StickySessionKind.PROMPT_CACHE):
            await sticky.upsert(kind.value, first.id, kind=kind)
    response = await async_client.patch("/api/accounts/protected", json={"reserveSecondaryPercent": 15})
    assert response.status_code == 200
    lb = get_proxy_service_for_app(app_instance)._load_balancer
    regular = await lb.select_account()
    assert regular.account and regular.account.id == "other"
    soft = await lb.select_account(sticky_key="prompt_cache", sticky_kind=StickySessionKind.PROMPT_CACHE)
    assert soft.account and soft.account.id == "other"
    hard = await lb.select_account(sticky_key="codex_session", sticky_kind=StickySessionKind.CODEX_SESSION)
    assert hard.account is None and hard.error_code == RESERVE_REACHED
    pinned = await lb.select_account(required_account_id=first.id, required_continuity_owner=True)
    assert pinned.account is None and pinned.error_code == RESERVE_REACHED
    scoped = await lb.select_account(account_ids=[first.id])
    assert scoped.account is None and scoped.error_code == RESERVE_REACHED
    for observe_only in (True, False):
        opportunistic = await lb.check_opportunistic_admission(
            account_ids=[first.id],
            model=None,
            prefer_earlier_reset_accounts=False,
            routing_strategy="capacity_weighted",
            budget_threshold_pct=100,
            observe_only=observe_only,
        )
        assert opportunistic.account is None and opportunistic.error_code == RESERVE_REACHED
    unauthorized = await lb.select_account(account_ids=[first.id], require_security_work_authorized=True)
    assert unauthorized.account is None and unauthorized.error_code == "no_security_work_authorized_accounts"
    excluded = await lb.select_account(exclude_account_ids={"other"})
    assert excluded.account is None and excluded.error_code == RESERVE_REACHED
    ambiguous = await lb.select_account(require_unambiguous_account=True)
    assert ambiguous.account is None and ambiguous.error_code != RESERVE_REACHED
    failure = await dispatch_reserve_failure(first)
    assert failure is not None and failure[0] == RESERVE_REACHED
    await get_routing_availability_cache().refresh_from_db()
    failure = await dispatch_reserve_failure(first)
    assert failure is not None and failure[0] == RESERVE_REACHED
    await _weekly(first.id, 84.9)
    assert await dispatch_reserve_failure(first) is None
    recovered = await lb.select_account(sticky_key="codex_session", sticky_kind=StickySessionKind.CODEX_SESSION)
    assert recovered.account is not None and recovered.account.id == first.id


# Adapted from @kostazol's backoff regression in #52 (70be3b46).
@pytest.mark.parametrize(("usage", "code"), [(None, RESERVE_UNAVAILABLE), (0, RESERVE_REACHED)])
async def test_hard_owner_backoff_fallback_respects_full_reserve(async_client, app_instance, usage, code):
    owner = await _account("owner")
    if usage is not None:
        await _weekly(owner.id, usage)
    balancer = get_proxy_service_for_app(app_instance)._load_balancer
    await balancer.record_error_backoff(owner)

    async def select_owner():
        return await balancer.select_account(required_account_id=owner.id, required_continuity_owner=True)

    assert (await balancer.select_account()).account is None
    admitted = await select_owner()
    assert admitted.account is not None and admitted.account.id == owner.id
    response = await async_client.patch(f"/api/accounts/{owner.id}", json={"reserveSecondaryPercent": 100})
    assert response.status_code == 200
    blocked = await select_owner()
    assert blocked.account is None and blocked.error_code == code


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/v1/responses/compact", "/backend-api/codex/alpha/search"])
@pytest.mark.parametrize(("age", "status", "code"), [(0, 429, RESERVE_REACHED), (500, 503, RESERVE_UNAVAILABLE)])
async def test_reserve_refuses_before_upstream_and_preserves_status(async_client, endpoint, age, status, code):
    account = await _account("protected")
    await _weekly(account.id, 85, age=age)
    response = await async_client.patch("/api/accounts/protected", json={"reserveSecondaryPercent": 15})
    assert response.status_code == 200
    body = (
        {"query": "example"}
        if endpoint.endswith("/search")
        else {"model": "gpt-5.1", "instructions": "test", "input": []}
    )
    response = await async_client.post(endpoint, json=body)
    assert response.status_code == status, response.text
    assert response.json()["error"]["code"] == code
    async with SessionLocal() as session:
        current = await session.get(Account, account.id)
        assert current and current.status == AccountStatus.ACTIVE


async def test_missing_data_blocks_synthetic_work_even_in_force_mode(async_client, app_instance):
    account = await _account("protected")
    response = await async_client.patch("/api/accounts/protected", json={"reservePrimaryPercent": 1})
    assert response.status_code == 200
    service = get_proxy_service_for_app(app_instance)
    for mode in ("normal", "force"):
        result = await service.warmup(mode=mode, headers={})
        assert result.total_accounts == 1
        assert not result.submitted and not result.failed
        assert [(item.account_id, item.reason) for item in result.skipped] == [(account.id, RESERVE_UNAVAILABLE)]
    with pytest.raises(ValueError, match="quota reserve"):
        await service.warmup(mode="strict", headers={})


@pytest.mark.parametrize("endpoint", ["/v1/responses", "/v1/responses/compact"])
async def test_reserve_activated_while_waiting_for_admission_prevents_dispatch(
    async_client, app_instance, monkeypatch, endpoint
):
    account = await _account("queued")
    await _weekly(account.id, 86)
    acquire = WorkAdmissionController.acquire_response_create
    admitted = 0

    async def activate(self, *, compact=False):
        nonlocal admitted
        admitted += 1
        response = await async_client.patch("/api/accounts/queued", json={"reserveSecondaryPercent": 15})
        assert response.status_code == 200
        return await acquire(self, compact=compact)

    monkeypatch.setattr(WorkAdmissionController, "acquire_response_create", activate)
    response = await async_client.post(endpoint, json={"model": "gpt-5.1", "instructions": "test", "input": []})
    assert response.status_code == 429, response.text
    assert response.json()["error"]["code"] == RESERVE_REACHED
    assert admitted == 1
    balancer = get_proxy_service_for_app(app_instance)._load_balancer
    assert await balancer.account_pressure_snapshot(account.id) == (0, 0, 0.0)
    async with SessionLocal() as session:
        current = await session.get(Account, account.id)
        assert current and current.status == AccountStatus.ACTIVE
