"""Durable, single-worker command handling and UTC scheduling."""

from __future__ import annotations

import logging
import threading
import uuid
from datetime import UTC, datetime, timedelta

from app.modules.runtime.schemas import LATEST_RELEASE_PAGE_URL, RELEASE_REPOSITORY
from app.updater import releases
from app.updater.journal import Journal, Record, State
from app.updater.lifecycle import Replacement
from app.updater.operations import Control
from app.updater.protocol import Action, Driver, Job, Outcome, Phase, Policy, Status
from app.updater.storage import Storage

logger = logging.getLogger(__name__)


class Conflict(Exception):
    """The action does not match the current state. No second job was started."""


def _now() -> datetime:
    return datetime.now(UTC)


def _window(policy: Policy, now: datetime) -> datetime | None:
    if not policy.auto_update:
        return None
    rounded = now.astimezone(UTC).replace(second=0, microsecond=0)
    if policy.schedule_utc:
        return rounded if rounded.strftime("%H:%M") == policy.schedule_utc else None
    return rounded.replace(minute=rounded.minute // 15 * 15)


class Manager:
    def __init__(self, journal: Journal, binding: str, deployment: Driver, storage: Storage, control: Control) -> None:
        self.journal = journal
        self.storage = storage
        self.control = control
        self.deployment = deployment
        self._mutex = threading.RLock()
        self._wake = threading.Event()
        self._busy = False
        self._poisoned = False
        self._checking = False
        self._deployment = Replacement(storage, control, deployment, self._phase, self._remember)
        saved = journal.load(binding)
        if saved is None:
            saved = State(binding=binding, current=control.ready())
            journal.save(saved)
        self._state = saved
        if saved.active:
            # A crash may have happened on either side of an external side effect.
            # Never infer that replaying it is safe, even for a partially written backup.
            self._finish("recovery_required", "Updater interrupted. Verify the deployment on the host.")

    def _write(self, state: State) -> None:
        if self._poisoned:
            raise RuntimeError("Reopen the journal before recovery")
        try:
            self.journal.save(state)
        except Exception:
            # fsync can fail on either side of the rename. Do not try to
            # finish, recover or replay a job against an uncertain journal.
            self._poisoned = True
            self._state = self._state.model_copy(update={"recovery_required": True})
            raise
        self._state = state

    def _idle(self) -> None:
        if self._state.active or self._state.recovery_required or self._checking:
            raise Conflict

    def status(self) -> Status:
        with self._mutex:
            state = self._state
        url = LATEST_RELEASE_PAGE_URL
        if state.latest is not None:
            url = f"https://github.com/{RELEASE_REPOSITORY}/releases/tag/v{state.latest}"
        elif state.policy.channel == "beta":
            url = f"https://github.com/{RELEASE_REPOSITORY}/releases"
        now = _now()
        return Status(
            current_version=state.current,
            latest_version=state.latest,
            update_available=bool(state.latest and releases.is_newer(state.latest, state.current)),
            checked_at=state.checked_at,
            release_url=url,
            policy=state.policy,
            availability="recovery_required" if state.recovery_required else "ready",
            deployment=self.deployment,
            active=state.active,
            history=state.history,
            storage_bytes=self.storage.size(state),
            points=[self.storage.point(rec, state, now) for rec in state.records],
        )

    def configure(self, policy: Policy) -> Status:
        with self._mutex:
            self._idle()
            state = self._state
            if policy.channel != state.policy.channel:
                state = state.model_copy(update={"latest": None, "checked_at": None, "attempted_version": None})
            if not policy.auto_update:
                state = state.model_copy(update={"attempted_version": None})
            self._write(state.model_copy(update={"policy": policy}))
            self._wake.set()
        return self.status()

    def check(self) -> Status:
        with self._mutex:
            self._idle()
            state = self._state
            if state.checked_at and _now() - state.checked_at < timedelta(seconds=30):
                return self.status()
            self._checking = True
        try:
            latest = releases.latest(state.policy.channel)
            with self._mutex:
                self._write(state.model_copy(update={"checked_at": _now(), "latest": latest}))
        finally:
            with self._mutex:
                self._checking = False
        return self.status()

    def start(self, action: Action, *, version: str | None = None, point_id: str | None = None) -> Status:
        with self._mutex:
            self._idle()
            state = self._state
            now = _now()
            if action == "install":
                if not version or version != state.latest or not releases.is_newer(version, state.current):
                    raise Conflict
                state = state.model_copy(update={"attempted_version": version})
            if action == "rollback":
                point = next((item for item in state.records if item.id == point_id), None)
                if point is None or not self.storage.point(point, state, now).can_rollback:
                    raise Conflict
                version = point.version
            job = Job(
                id=uuid.uuid4().hex,
                action=action,
                from_version=state.current,
                to_version=version,
                phase="checking" if action != "cleanup" else "cleaning",
                status="running",
                started_at=now,
            )
            self._write(state.model_copy(update={"active": job, "selected_point": point_id}))
            self._wake.set()
            return self.status()

    def _phase(self, phase: Phase) -> None:
        with self._mutex:
            job = self._state.active
            if job is None:
                raise Conflict
            self._write(self._state.model_copy(update={"active": job.model_copy(update={"phase": phase})}))

    def _remember(self, record: Record) -> None:
        with self._mutex:
            self._write(self._state.model_copy(update={"records": [record, *self._state.records]}))

    def _record_retention(self, records: list[Record]) -> None:
        with self._mutex:
            self._write(self._state.model_copy(update={"records": records}))

    def _finish(self, outcome: Outcome, message: str | None, *, cleanup_incomplete: bool = False) -> None:
        with self._mutex:
            state = self._state
            job = state.active
            if job is None:
                raise Conflict
            final: Phase = "failed"
            if outcome == "succeeded":
                final = "complete"
                if job.to_version:
                    state = state.model_copy(update={"current": job.to_version})
                if job.action == "rollback":
                    state = state.model_copy(update={"policy": state.policy.model_copy(update={"auto_update": False})})
            elif outcome == "recovery_required":
                final = "recovery_required"
            result = job.model_copy(
                update={
                    "status": outcome,
                    "phase": final,
                    "finished_at": _now(),
                    "cleanup_incomplete": cleanup_incomplete,
                    "message": message,
                }
            )
            self._write(
                state.model_copy(
                    update={
                        "active": None,
                        "selected_point": None,
                        "history": [result, *state.history[:49]],
                        "recovery_required": outcome == "recovery_required",
                    }
                )
            )

    def reconcile(self, expected: str) -> None:
        """Host-only acknowledgement after a human checks traffic, backups and all writers."""
        with self._mutex:
            if not self._state.recovery_required or self._state.active or self.control.ready() != expected:
                raise Conflict
            policy = self._state.policy.model_copy(update={"auto_update": False})
            self._write(
                self._state.model_copy(
                    update={
                        "recovery_required": False,
                        "current": expected,
                        "policy": policy,
                    }
                )
            )

    def perform(self) -> None:
        with self._mutex:
            state = self._state
            job = state.active
            if not job or self._busy or self._poisoned:
                return
            self._busy = True
        try:
            outcome: Outcome = "succeeded"
            message: str | None = None
            cleanup_incomplete = False
            if job.action != "cleanup":
                outcome = self._deployment.run(state, job)
                if outcome == "recovery_required":
                    message = "Verify traffic fencing, software and data on the host before resuming."
                elif outcome == "recovered":
                    message = "Replacement failed. The previous software and data were restored and verified."
                elif outcome == "failed":
                    message = "Update stopped before replacement. Check the selected release and the host checks."
            if outcome == "succeeded" and (job.action == "cleanup" or state.policy.auto_cleanup):
                self._phase("cleaning")
                try:
                    retained = self.storage.prune(self._state, _now(), self._record_retention)
                    self._record_retention(retained)
                except Exception as exc:
                    cleanup_incomplete = True
                    logger.warning("Cleanup stopped for %s (%s)", job.id, type(exc).__name__)
                    if job.action == "cleanup":
                        outcome = "failed"
                    message = "Storage cleanup was incomplete. Check the private recovery directory."
            self._finish(outcome, message, cleanup_incomplete=cleanup_incomplete)
        except Exception:
            # Failure to write the terminal record must stop all further work.
            self._finish("recovery_required", "Unexpected interruption. Inspect the host before resuming.")
        finally:
            with self._mutex:
                self._busy = False

    def tick(self, now: datetime) -> None:
        with self._mutex:
            self._idle()
            state = self._state
            window = _window(state.policy, now)
            if window is None or (state.last_window and state.last_window >= window):
                return
            self._write(state.model_copy(update={"last_window": window}))
        status = self.check()
        with self._mutex:
            current = self._state
            version = status.latest_version
            if (
                current.policy == state.policy
                and current.current == state.current
                and status.update_available
                and version
                and version != current.attempted_version
            ):
                self.start("install", version=version)

    def worker(self, stopped: threading.Event) -> None:
        while not stopped.is_set():
            self._wake.clear()
            try:
                if self._state.active:
                    self.perform()
                else:
                    self.tick(_now())
            except Conflict:
                pass
            except Exception as exc:
                if self._poisoned:
                    # A failed persistence layer cannot safely confirm another job.
                    logger.critical("Updater worker halted (%s)", type(exc).__name__)
                    return
                logger.warning("Release check failed (%s)", type(exc).__name__)
            self._wake.wait(15)

    def wake(self) -> None:
        self._wake.set()
