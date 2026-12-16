from __future__ import annotations

import asyncio
import logging
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import TYPE_CHECKING

import anyio
from sqlalchemy import Connection, case, event, inspect, literal, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Mapper, Session, SessionTransaction, object_session

from app.core.balancer import ROUTING_BLOCKED_REAUTH_REASONS
from app.core.cache.invalidation import (
    NAMESPACE_ACCOUNT_ROUTING,
    NAMESPACE_ACCOUNT_SELECTION,
    get_cache_invalidation_poller,
)
from app.core.clock import REAL_SCHEDULER, Scheduler, scheduler_for
from app.core.shutdown import wait_for_tasks_to_drain
from app.core.utils.shared_future import wait_on_shared_future
from app.db.models import Account, AccountStatus
from app.db.session import SessionLocal, close_session, engine

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.modules.proxy.load_balancer import SelectionInputs

logger = logging.getLogger(__name__)

_AssignedAccountsKey = tuple[str, ...] | None
_CacheKey = tuple[str | None, str | None, str | None, str, _AssignedAccountsKey]


@dataclass(slots=True)
class _CachedSelectionInputs:
    data: SelectionInputs
    expires_at: float


class AccountSelectionCache:
    def __init__(self, ttl_seconds: int | None = None) -> None:
        if ttl_seconds is None:
            import sys

            ttl_seconds = 0 if "pytest" in sys.modules else 5
        if ttl_seconds < 0:
            raise ValueError("ttl_seconds must be non-negative")
        self._ttl_seconds = ttl_seconds
        self._cache: dict[_CacheKey, _CachedSelectionInputs] = {}
        self._lock = anyio.Lock()
        self._generation: int = 0

    @property
    def generation(self) -> int:
        return self._generation

    async def get(self, key: _CacheKey = (None, None, None, "", None)) -> SelectionInputs | None:
        if self._ttl_seconds == 0:
            return None
        entry = self._cache.get(key)
        if entry is None:
            return None
        if time.monotonic() >= entry.expires_at:
            return None
        return entry.data

    async def set(
        self,
        data: SelectionInputs,
        key: _CacheKey = (None, None, None, "", None),
        *,
        generation: int | None = None,
    ) -> None:
        async with self._lock:
            if generation is not None and generation != self._generation:
                return
            self._cache[key] = _CachedSelectionInputs(
                data=data,
                expires_at=time.monotonic() + self._ttl_seconds,
            )

    def invalidate(self, *, propagate: bool = True) -> None:
        """Invalidate the local cache and, unless ``propagate`` is False, enqueue a
        coalesced cross-replica ``account_selection`` bump.

        The cache-invalidation poller callback registers ``propagate=False`` so a
        remote bump never re-bumps (feedback-loop prevention).
        """
        self._generation += 1
        self._cache.clear()
        if propagate:
            poller = get_cache_invalidation_poller()
            if poller is not None:
                poller.request_bump(NAMESPACE_ACCOUNT_SELECTION)


_ROUTING_UNAVAILABLE_STATUSES = frozenset(
    {
        AccountStatus.PAUSED,
        AccountStatus.DEACTIVATED,
    }
)
_OBSERVE_MISSING_STATUS_TIMEOUT_SECONDS = 1.0


# Use a single routing status per account. A rejection has the same dispatch
# effect as deactivation, without exposing stored reasons or changing DB status.
_ROUTING_STATUS = case(
    (
        Account.deactivation_reason.in_(ROUTING_BLOCKED_REAUTH_REASONS),
        literal(AccountStatus.DEACTIVATED, type_=Account.status.type),
    ),
    else_=Account.status,
)


class RoutingAvailabilityCache:
    """Cluster-coherent view of which accounts are unavailable for routing.

    The cache keeps a snapshot of committed account statuses (``{account_id: status}``)
    seeded at poller start and rebuilt on every ``account_routing`` bump. An account is
    unavailable if paused, deactivated, explicitly rejected, absent from the
    snapshot, or covered by a local mark (covering the window between a mark and the
    snapshot rebuild). RATE_LIMITED and QUOTA_EXCEEDED deliberately do NOT map to
    unavailable, preserving cooldown-state bridge-session reuse.

    When the snapshot is unseeded (unit tests, poller not running) the cache degrades
    to the historical process-local set semantics.
    """

    def __init__(
        self,
        session_factory: Callable[[], AsyncSession] | None = None,
        *,
        scheduler: Scheduler | None = None,
    ) -> None:
        self._session_factory = session_factory
        self._scheduler = scheduler or REAL_SCHEDULER
        self._snapshot: dict[str, AccountStatus] | None = None
        self._reserve_ids: set[str] = set()
        self._reserve_edits: dict[str, object] = {}
        self._local_marks: dict[str, object] = {}
        self._local_clears: dict[str, object] = {}
        self._refresh_lock = anyio.Lock()
        self._cleanup_tasks: set[asyncio.Task[None]] = set()

    @property
    def seeded(self) -> bool:
        return self._snapshot is not None

    def mark_unavailable(self, account_id: str) -> None:
        self._local_clears.pop(account_id, None)
        self._local_marks[account_id] = object()
        _request_account_routing_bump()

    def clear_unavailable(self, account_id: str) -> None:
        self._local_marks.pop(account_id, None)
        self._local_clears[account_id] = object()
        if self._snapshot is not None:
            self._snapshot[account_id] = AccountStatus.ACTIVE
        _request_account_routing_bump()

    def locally_blocked(self, account_id: str) -> bool:
        return account_id in self._local_marks

    def mark_reserve_changed(self, account_id: str) -> None:
        # Old sockets hold detached accounts. Re-read policy on their next turn,
        # even if an older refresh is currently publishing its snapshot.
        self._reserve_edits[account_id] = object()
        _request_account_routing_bump()

    def requires_reserve_check(self, account_id: str) -> bool:
        return account_id in self._reserve_ids or account_id in self._reserve_edits

    def requires_reauth(self, account_id: str) -> bool:
        return self._snapshot is not None and self._snapshot.get(account_id) == AccountStatus.REAUTH_REQUIRED

    def is_unavailable(self, account_id: str) -> bool:
        if self.locally_blocked(account_id):
            return True
        snapshot = self._snapshot
        if snapshot is None:
            return False
        status = snapshot.get(account_id)
        return status is None or status in _ROUTING_UNAVAILABLE_STATUSES

    def _start_session_close(
        self,
        session: AsyncSession,
        *,
        scheduler: Scheduler,
    ) -> asyncio.Task[None]:
        task = scheduler.create_task(
            self._close_session(session),
            name="routing-availability-cache-session-close",
        )
        self._cleanup_tasks.add(task)
        task.add_done_callback(self._finish_cleanup_task)
        return task

    async def _close_session(self, session: AsyncSession) -> None:
        await close_session(session)

    def _finish_cleanup_task(self, task: asyncio.Task[None]) -> None:
        try:
            if task.cancelled():
                return
            exc = task.exception()
            if exc is not None:
                logger.warning("Routing availability cache session cleanup failed", exc_info=exc)
        finally:
            self._cleanup_tasks.discard(task)

    async def drain_cleanup_tasks(self, timeout_seconds: float) -> bool:
        """Wait for deferred session cleanup tasks to finish before shutdown."""
        pending = await wait_for_tasks_to_drain(self._cleanup_tasks, timeout_seconds)
        for task in sorted(pending, key=lambda pending_task: pending_task.get_name()):
            logger.warning(
                "Routing availability cache cleanup task did not drain before shutdown: %s",
                task.get_name(),
            )
        return not pending

    async def observe_missing_status(self, account_id: str) -> None:
        """Fill a seeded snapshot miss for a newly connected socket."""
        snapshot = self._snapshot
        if snapshot is None or account_id in snapshot or account_id in self._local_marks:
            return
        scheduler = scheduler_for(self)
        try:
            with scheduler.fail_after(_OBSERVE_MISSING_STATUS_TIMEOUT_SECONDS):
                sql_error: SQLAlchemyError | None = None
                async with self._refresh_lock:
                    snapshot = self._snapshot
                    if snapshot is None or account_id in snapshot or account_id in self._local_marks:
                        return
                    factory = self._session_factory or SessionLocal
                    session = factory()
                    status: AccountStatus | None = None
                    try:
                        status = await session.scalar(select(_ROUTING_STATUS).where(Account.id == account_id))
                    except SQLAlchemyError as exc:
                        sql_error = exc
                    finally:
                        close_task = self._start_session_close(session, scheduler=scheduler)
                    if sql_error is None:
                        await wait_on_shared_future(close_task)
                        # A pause or deletion may have been marked while the read
                        # was in flight. The local mark stays authoritative.
                        if (
                            status is not None
                            and snapshot is self._snapshot
                            and account_id not in snapshot
                            and account_id not in self._local_marks
                        ):
                            snapshot[account_id] = status
                            # This narrow lookup did not read the reserve columns.
                            self._reserve_ids.add(account_id)
                if sql_error is not None:
                    await wait_on_shared_future(close_task)
                    raise sql_error
        except (SQLAlchemyError, TimeoutError):
            logger.warning("Could not observe missing WebSocket account status", exc_info=True)

    async def refresh_from_db(self) -> None:
        """Rebuild the snapshot from committed account statuses.

        Local overlay marks whose committed status became routable again are dropped —
        this is what lets a reactivation or re-authentication served by another replica
        clear this replica's marker without a restart. Only marks that already existed
        when this refresh started are eligible to be dropped. A mark added or renewed
        while the SELECT is in flight may reflect a status committed after the read.
        Such marks are preserved and re-evaluated by the next refresh,
        which the mark's own queued ``account_routing`` bump guarantees.

        Database errors propagate to the caller: when invoked as an
        ``account_routing`` invalidation callback the poller then leaves the
        namespace version unacknowledged and retries on the next poll cycle, so
        a transient failure cannot make a replica permanently miss a pause,
        deletion, or deactivation.
        """
        # A full refresh and a point observation publish in read order.
        async with self._refresh_lock:
            marks_before_refresh = self._local_marks.copy()
            clears_before_refresh = self._local_clears.copy()
            edits_before_refresh = self._reserve_edits.copy()
            factory = self._session_factory or SessionLocal
            session = factory()
            try:
                reserved = (Account.reserve_primary_percent > 0) | (Account.reserve_secondary_percent > 0)
                result = await session.execute(select(Account.id, _ROUTING_STATUS, reserved))
                rows = result.all()
                snapshot: dict[str, AccountStatus] = {account_id: status for account_id, status, _ in rows}
                reserve_ids = {account_id for account_id, _, protected in rows if protected}
            finally:
                await close_session(session)
            # Preserve local reactivations/clears made after this refresh began so an
            # older PAUSED/DEACTIVATED read cannot overwrite an intervening reactivation.
            for account_id, clear in self._local_clears.items():
                if clear is not clears_before_refresh.get(account_id):
                    snapshot[account_id] = AccountStatus.ACTIVE
            self._local_clears.clear()
            self._snapshot = snapshot
            self._reserve_ids = reserve_ids
            self._reserve_edits = {
                key: token for key, token in self._reserve_edits.items() if token is not edits_before_refresh.get(key)
            }
            self._local_marks = {
                account_id: mark
                for account_id, mark in self._local_marks.items()
                if mark is not marks_before_refresh.get(account_id)
                or (status := snapshot.get(account_id)) is None
                or status in _ROUTING_UNAVAILABLE_STATUSES
            }

    def reset(self) -> None:
        """Drop all state (snapshot back to unseeded). Test isolation helper."""
        self._snapshot = None
        self._reserve_ids.clear()
        self._reserve_edits.clear()
        self._local_marks.clear()
        self._local_clears.clear()


_account_selection_cache = AccountSelectionCache()
_routing_availability_cache = RoutingAvailabilityCache()


def get_account_selection_cache() -> AccountSelectionCache:
    return _account_selection_cache


def get_routing_availability_cache() -> RoutingAvailabilityCache:
    return _routing_availability_cache


def _request_account_routing_bump() -> None:
    poller = get_cache_invalidation_poller()
    if poller is not None:
        poller.request_bump(NAMESPACE_ACCOUNT_ROUTING)


def mark_account_routing_unavailable(account_id: str) -> None:
    _routing_availability_cache.mark_unavailable(account_id)


def clear_account_routing_unavailable(account_id: str) -> None:
    _routing_availability_cache.clear_unavailable(account_id)


def clear_all_account_routing_unavailable() -> None:
    _routing_availability_cache.reset()


def is_account_routing_unavailable(account_id: str) -> bool:
    return _routing_availability_cache.is_unavailable(account_id)


async def propagate_account_routing_change() -> bool:
    """Durably bump the ``account_routing`` namespace before returning.

    Used by API-endpoint mutation paths (pause/reactivate/delete, OAuth re-auth,
    proxy-binding reactivation) so the cross-replica signal is written before the
    HTTP response returns. Returns False when no poller is wired or the bump failed
    after retries; the coalesced bump enqueued by ``mark_``/``clear_`` remains the
    fallback path.
    """
    poller = get_cache_invalidation_poller()
    if poller is None:
        return False
    return await poller.bump(NAMESPACE_ACCOUNT_ROUTING)


# Repository bulk writes publish explicitly. A tracked ORM edit bypasses
# those methods. Buffer only availability changes until the outer commit.
_ROUTING_EDITS = "codex_lb_routing_edits"
_ROUTING_COMMIT = "codex_lb_routing_commit"


@event.listens_for(Account, "after_update")
def _capture_account_edit(_mapper: Mapper[Account], connection: Connection, account: Account) -> None:
    if connection.engine is not engine.sync_engine:
        return
    attrs = inspect(account).attrs
    if not (attrs.status.history.has_changes() or attrs.deactivation_reason.history.has_changes()):
        return
    session = object_session(account)
    if session is None:
        return
    transaction = session.get_nested_transaction() or session.get_transaction()
    unavailable = (
        account.status in _ROUTING_UNAVAILABLE_STATUSES or account.deactivation_reason in ROUTING_BLOCKED_REAUTH_REASONS
    )
    session.info.setdefault(_ROUTING_EDITS, {}).setdefault(transaction, {})[account.id] = unavailable


@event.listens_for(Session, "after_commit")
def _record_account_commit(session: Session) -> None:
    pending = session.info.get(_ROUTING_EDITS)
    if not pending:
        return
    transaction = session.get_nested_transaction() or session.get_transaction()
    if transaction is None:
        return
    if transaction.parent is not None:
        pending.setdefault(transaction.parent, {}).update(pending.pop(transaction, {}))
    else:
        session.info[_ROUTING_COMMIT] = transaction


@event.listens_for(Session, "after_transaction_end")
def _finish_account_edits(session: Session, transaction: SessionTransaction) -> None:
    """Publish synchronously after outer commit listeners, discarding rolled-back edits."""
    pending = session.info.get(_ROUTING_EDITS)
    if pending is None:
        return
    edits = pending.pop(transaction, {})
    if not pending:
        session.info.pop(_ROUTING_EDITS, None)
    if transaction.parent is not None or session.info.pop(_ROUTING_COMMIT, None) is not transaction or not edits:
        return
    for account_id, unavailable in edits.items():
        if unavailable:
            mark_account_routing_unavailable(account_id)
        else:
            clear_account_routing_unavailable(account_id)
    get_account_selection_cache().invalidate()
