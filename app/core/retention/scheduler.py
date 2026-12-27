from __future__ import annotations

import asyncio
import contextlib
import logging
from dataclasses import dataclass, field

from app.core.retention.job import run_archive_retention_pass, run_retention_pass
from app.core.scheduling.leader_election_handle import get_leader_election as _get_leader_election

logger = logging.getLogger(__name__)

RETENTION_INTERVAL_SECONDS = 3600
ARCHIVE_INTERVAL_SECONDS = 60


@dataclass(slots=True)
class DataRetentionScheduler:
    """Run hourly database maintenance on the leader and local archive cleanup on each replica.

    Retention is a runtime (dashboard) setting, so enablement cannot be
    frozen at startup: the pass re-resolves the SettingsCache-backed effective
    windows on every tick. The database tick never short-circuits on disabled windows
    because the model-source pin purge inside the pass is not opt-in (pins
    carry their own ``purge_at``); the pass stays gated behind the
    heartbeat-renewed ``run_if_leader`` so at most one instance prunes at a
    time.
    """

    interval_seconds: int
    _task: asyncio.Task[None] | None = None
    _archive_task: asyncio.Task[None] | None = None
    _stop: asyncio.Event = field(default_factory=asyncio.Event)
    _lock: asyncio.Lock = field(default_factory=asyncio.Lock)

    async def start(self) -> None:
        self._stop.clear()
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self._run_loop())
        if self._archive_task is None or self._archive_task.done():
            self._archive_task = asyncio.create_task(self._archive_loop())

    async def stop(self) -> None:
        self._stop.set()
        if self._task:
            self._task.cancel()
        if self._archive_task:
            # The worker may be unlinking files. Join it before stopping the scheduler.
            await self._archive_task
            self._archive_task = None
        if self._task:
            with contextlib.suppress(asyncio.CancelledError):
                await self._task
            self._task = None

    async def _archive_loop(self) -> None:
        # Every replica owns its own directory, including non-leaders.
        while not self._stop.is_set():
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=ARCHIVE_INTERVAL_SECONDS)
                return
            except TimeoutError:
                pass
            try:
                await run_archive_retention_pass()
            except Exception:
                logger.exception("Conversation archive cleanup failed")

    async def _run_loop(self) -> None:
        while not self._stop.is_set():
            await self._prune_once()
            try:
                await asyncio.wait_for(self._stop.wait(), timeout=self.interval_seconds)
            except asyncio.TimeoutError:
                continue

    async def _prune_once(self) -> None:
        await _get_leader_election().run_if_leader(self._prune_as_leader)

    async def _prune_as_leader(self) -> None:
        async with self._lock:
            try:
                await run_retention_pass()
            except Exception:
                logger.exception("Data retention pass failed")


def build_data_retention_scheduler() -> DataRetentionScheduler:
    return DataRetentionScheduler(interval_seconds=RETENTION_INTERVAL_SECONDS)
