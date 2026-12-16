"""Re-check account policy before queued work or a reused connection can spend quota."""

from __future__ import annotations

import logging
import sqlite3

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import load_only

from app.core.clients.proxy import ProxyResponseError
from app.core.clock import REAL_CLOCK, REAL_SCHEDULER, Clock, Scheduler
from app.core.errors import openai_error
from app.core.usage import capacity_for_plan
from app.db.models import Account
from app.db.session import get_background_session
from app.modules.proxy.account_cache import get_routing_availability_cache
from app.modules.usage.repository import UsageRepository
from app.modules.usage.reserves import RESERVE_REACHED, RESERVE_UNAVAILABLE, has_reserve, reserve_block, reserve_failure

logger = logging.getLogger(__name__)


async def dispatch_reserve_failure(
    account: Account, *, clock: Clock = REAL_CLOCK, scheduler: Scheduler = REAL_SCHEDULER
) -> tuple[str, str] | None:
    # Ordinary connections incur no extra queries. An older account snapshot
    # can predate a dashboard edit or an invalidation from another replica.
    if not has_reserve(account) and not get_routing_availability_cache().requires_reserve_check(account.id):
        return None
    try:
        with scheduler.fail_after(2.0):
            async with get_background_session() as session:
                current = await session.scalar(
                    select(Account)
                    .where(Account.id == account.id)
                    .options(
                        load_only(Account.reserve_primary_percent, Account.reserve_secondary_percent, Account.plan_type)
                    )
                )
                if current is None:
                    return RESERVE_UNAVAILABLE, "The account reserve could not be verified."
                if not has_reserve(current):
                    return None
                usage = UsageRepository(session)
                ids = (account.id,)
                primary = await usage.latest_by_account(window="primary", account_ids=ids)
                secondary = await usage.latest_by_account(window="secondary", account_ids=ids)
                monthly = (
                    await usage.latest_by_account(window="monthly", account_ids=ids)
                    if capacity_for_plan(current.plan_type, "monthly") is not None
                    else {}
                )
                block = reserve_block(
                    current,
                    primary.get(account.id),
                    secondary.get(account.id),
                    monthly=monthly.get(account.id),
                    now=clock.time(),
                )
                return reserve_failure(block) if block else None
    except (SQLAlchemyError, sqlite3.Error, TimeoutError):
        logger.warning("Unable to verify account reserve before dispatch", exc_info=True)
        return RESERVE_UNAVAILABLE, "The account reserve could not be verified."


def reserve_refusal(failure: tuple[str, str]) -> ProxyResponseError:
    code, message = failure
    reached = code == RESERVE_REACHED
    return ProxyResponseError(
        429 if reached else 503,
        openai_error(code, message, error_type="rate_limit_error" if reached else "server_error"),
        local_pre_dispatch_refusal=True,
    )


async def enforce_dispatch_reserve(account: Account, *, clock: Clock, scheduler: Scheduler) -> None:
    failure = await dispatch_reserve_failure(account, clock=clock, scheduler=scheduler)
    if failure is not None:
        raise reserve_refusal(failure)
