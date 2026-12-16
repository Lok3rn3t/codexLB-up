"""Serialized application replacement with a database-matched safety point."""

from __future__ import annotations

import logging
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from app.updater import releases
from app.updater.journal import Record, State
from app.updater.operations import Control
from app.updater.protocol import Driver, Job, Outcome, Phase
from app.updater.storage import Storage

logger = logging.getLogger(__name__)


class Replacement:
    def __init__(
        self,
        storage: Storage,
        control: Control,
        deployment: Driver,
        phase: Callable[[Phase], None],
        remember: Callable[[Record], None],
    ) -> None:
        self.storage = storage
        self.control = control
        self.driver = storage.driver
        self.deployment = deployment
        self.phase = phase
        self.remember = remember

    def _preflight(self, state: State, job: Job, stage: Path) -> Path:
        if job.action == "rollback":
            point = next(r for r in state.records if r.id == state.selected_point)
            if not self.storage.point(point, state, datetime.now(UTC)).can_rollback:
                raise RuntimeError("Selected backup is unavailable")
            self.storage.preflight(point)
            return self.storage.root / point.id / "software"
        candidate = releases.latest(state.policy.channel)
        if candidate != job.to_version or not releases.is_newer(candidate, job.from_version):
            raise RuntimeError("Release changed or is no longer newer")
        self.phase("preparing")
        artifact = releases.prepare(candidate, self.deployment, stage)
        self.driver.stage(candidate, artifact, stage)
        self.driver.ensure_available(stage)
        return stage

    def _restart(
        self,
        state: State,
        job: Job,
        target: Path,
        old: Path,
    ) -> Outcome:
        # After a failed traffic gate or ambiguous stop, no copy may be
        # restored until the updater has proven that all writers have stopped.
        self.phase("draining")
        self.control.fence()
        try:
            self.control.drain(job.from_version)
        except Exception:
            self.phase("recovering")
            self.control.resume(job.from_version)
            self.control.verify(job.from_version)
            self.control.unfence()
            return "failed"
        self.driver.stop()
        self.phase("backing_up")
        try:
            safety = self.storage.save(job.id, job.from_version, datetime.now(UTC))
        except Exception:
            # No migration or restore has started. Restart the original with its
            # original data instead of trusting a potentially incomplete copy.
            self.phase("recovering")
            self.driver.activate(old)
            self.control.verify(job.from_version)
            self.control.unfence()
            return "failed"
        self.remember(safety)
        try:
            if state.selected_point is not None:
                self.phase("restoring")
                self.storage.backups.restore(self.storage.root / state.selected_point / "data")
            self.phase("installing")
            self.driver.activate(target)
            self.phase("verifying")
            if job.to_version is None:
                raise RuntimeError("Missing deployment version")
            self.control.verify(job.to_version)
        except Exception:
            self.phase("recovering")
            self.driver.stop()
            self.storage.preflight(safety)
            self.storage.backups.restore(old.parent / "data")
            self.driver.activate(old)
            self.control.verify(job.from_version)
            self.control.unfence()
            return "recovered"
        # Do not roll data back if reopening traffic itself is ambiguous.
        self.control.unfence()
        return "succeeded"

    def run(self, state: State, job: Job) -> Outcome:
        stage = self.storage.root / ("stage-" + job.id)
        outcome: Outcome = "failed"
        owns_stage = owns_safety = False
        try:
            if job.action == "install":
                stage.mkdir(mode=0o700)
                owns_stage = True
            target = self._preflight(state, job, stage)
            if self.driver.captured_version(target) != job.to_version:
                raise RuntimeError("The prepared software has an unexpected version")
            if self.control.ready() != job.from_version:
                raise RuntimeError("Running version changed")
            self.phase("preparing")
            (self.storage.root / job.id).mkdir(mode=0o700)
            owns_safety = True
            old = self.storage.capture(job.id)
            if self.driver.captured_version(old) != job.from_version:
                raise RuntimeError("The running and captured versions disagree")
            outcome = "recovery_required"
            outcome = self._restart(state, job, target, old)
        except Exception as exc:
            # Command output, URLs and paths may contain operator secrets.
            logger.warning("Operation %s stopped (%s)", job.id, type(exc).__name__)
        if outcome != "recovery_required":
            try:
                if owns_stage:
                    self.storage.discard(stage)
                if outcome == "failed" and owns_safety:
                    self.storage.drop(job.id)
            except Exception as exc:
                logger.warning("Could not release staging for %s (%s)", job.id, type(exc).__name__)
        return outcome
