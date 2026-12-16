"""Failure boundaries around the durable journal and the worker's external effects."""

from __future__ import annotations

from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Event
from unittest.mock import Mock, call

import pytest

from app.updater import backups, journal, releases, storage
from app.updater.backups import Backups
from app.updater.journal import Journal, State
from app.updater.manager import Conflict, Manager
from app.updater.operations import Control, Driver
from app.updater.protocol import DEFAULT_POLICY
from app.updater.storage import Storage

pytestmark = pytest.mark.unit
OLD, NEW = "1.27.6", "1.27.7"


class _Host:
    def __init__(self, root: Path) -> None:
        self.root = root
        self.control = Mock(spec=Control)
        self.control.ready.return_value = OLD
        self.driver = Mock(spec=Driver)
        self.driver.stage.side_effect = lambda version, _, path: (path / "version").write_text(version)
        self.driver.capture.side_effect = lambda path: (path / "version").write_text(self.control.ready.return_value)
        self.driver.captured_version.side_effect = lambda path: (path / "version").read_text()
        self.driver.available.side_effect = lambda path: (path / "version").is_file()
        self.backups = Mock(spec=Backups)
        self.backups.save.side_effect = lambda path: (path / "snapshot").write_text("original")
        self.backups.available.side_effect = lambda path: (path / "snapshot").is_file()
        self.storage = Storage(root, self.driver, self.backups)
        self.journal = Journal(root)
        self.manager = self.open()

    def open(self) -> Manager:
        return Manager(self.journal, "host", "docker", self.storage, self.control)

    def restart(self) -> Manager:
        self.journal.close()
        self.journal = Journal(self.root)
        self.manager = self.open()
        return self.manager

    def queue(self) -> str:
        self.manager.check()
        job = self.manager.start("install", version=NEW).active
        assert job
        return job.id

    def assert_safety_copy(self, identity: str, version: str = OLD) -> None:
        assert (self.root / identity / "software" / "version").read_text() == version
        assert (self.root / identity / "data" / "snapshot").read_text() == "original"


@pytest.fixture
def host(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[_Host]:
    monkeypatch.setattr(releases, "latest", Mock(return_value=NEW))
    monkeypatch.setattr(releases, "prepare", Mock(return_value="artifact"))
    host = _Host(tmp_path.resolve() / "state")
    try:
        yield host
    finally:
        host.journal.close()


def test_only_one_worker_can_cross_the_traffic_gate(host: _Host) -> None:
    at_gate, proceed = Event(), Event()

    def pause() -> None:
        at_gate.set()
        assert proceed.wait(10)

    host.control.fence.side_effect = pause
    identity = host.queue()
    with ThreadPoolExecutor(max_workers=2) as pool:
        worker = pool.submit(host.manager.perform)
        try:
            assert at_gate.wait(5)
            pool.submit(host.manager.perform).result(timeout=3)
            with pytest.raises(Conflict):
                host.manager.start("install", version=NEW)
            with pytest.raises(Conflict):
                host.manager.tick(datetime.now(UTC))
            with pytest.raises(Conflict):
                host.manager.configure(DEFAULT_POLICY)
            with pytest.raises(RuntimeError, match="locked"):
                Journal(host.root)
        finally:
            proceed.set()
        worker.result(timeout=5)
    host.control.fence.assert_called_once()
    host.driver.stop.assert_called_once()
    host.driver.activate.assert_called_once()
    assert [(job.id, job.status) for job in host.manager.status().history] == [(identity, "succeeded")]


@pytest.mark.parametrize("failed_step", ["stop_candidate", "unfence"])
def test_ambiguous_external_effect_keeps_all_material_until_reconciled(host: _Host, failed_step: str) -> None:
    host.manager.configure(DEFAULT_POLICY.model_copy(update={"auto_update": True, "keep_versions": 0}))
    if failed_step == "stop_candidate":
        host.control.verify.side_effect = RuntimeError("unhealthy")
        host.driver.stop.side_effect = [None, TimeoutError()]
    else:
        host.control.unfence.side_effect = TimeoutError()
    identity = host.queue()
    host.manager.perform()
    assert host.manager.status().availability == "recovery_required"
    manager = host.restart()
    with pytest.raises(Conflict):
        manager.start("cleanup")
    with pytest.raises(Conflict):
        manager.tick(datetime.now(UTC))
    manager.perform()
    host.driver.activate.assert_called_once()
    host.backups.restore.assert_not_called()
    host.driver.discard.assert_not_called()
    assert host.control.unfence.call_count == int(failed_step == "unfence")
    host.assert_safety_copy(identity)
    assert (host.root / f"stage-{identity}" / "version").read_text() == NEW
    with pytest.raises(Conflict):
        manager.reconcile(NEW)
    host.control.ready.return_value = NEW
    manager.reconcile(NEW)
    status = host.restart().status()
    assert (status.availability, status.current_version, status.policy.auto_update) == ("ready", NEW, False)


def test_crash_during_activation_never_replays_or_prunes_on_startup(host: _Host) -> None:
    class PowerLoss(BaseException):
        pass

    host.driver.activate.side_effect = PowerLoss()
    identity = host.queue()
    with pytest.raises(PowerLoss):
        host.manager.perform()
    for _ in range(2):
        manager = host.restart()
        manager.perform()
        assert manager.status().availability == "recovery_required"
        assert [(job.id, job.status) for job in manager.status().history] == [(identity, "recovery_required")]
        with pytest.raises(Conflict):
            manager.start("cleanup")
    host.driver.activate.assert_called_once()
    host.control.unfence.assert_not_called()
    host.assert_safety_copy(identity)


def test_terminal_write_failure_cannot_reenter_or_delete_the_safety_copy(
    host: _Host, monkeypatch: pytest.MonkeyPatch
) -> None:
    identity = host.queue()
    save = host.journal.save

    def fail_terminal_write(state: State) -> None:
        if state.active is None:
            raise OSError("disk full")
        save(state)

    monkeypatch.setattr(host.journal, "save", fail_terminal_write)
    with pytest.raises((OSError, RuntimeError)):
        host.manager.perform()
    host.assert_safety_copy(identity)
    assert host.manager.status().availability == "recovery_required"
    host.manager.perform()
    host.assert_safety_copy(identity)
    host.driver.stage.assert_called_once()
    host.driver.activate.assert_called_once()
    assert host.restart().status().availability == "recovery_required"


def test_post_rename_sync_failure_blocks_stale_in_memory_state(host: _Host, monkeypatch: pytest.MonkeyPatch) -> None:
    host.manager.check()
    with monkeypatch.context() as patch:
        patch.setattr(journal, "_sync_directory", Mock(side_effect=OSError("sync failed")))
        with pytest.raises(OSError):
            host.manager.start("install", version=NEW)
    persisted = host.journal.load("host")
    assert persisted and persisted.active
    assert host.manager.status().availability == "recovery_required"
    with pytest.raises(Conflict):
        host.manager.start("install", version=NEW)
    manager = host.restart()
    manager.perform()
    assert manager.status().history[0].id == persisted.active.id
    assert manager.status().availability == "recovery_required"
    host.driver.stage.assert_not_called()
    host.control.fence.assert_not_called()


def test_failed_rollback_and_failed_recovery_keep_both_points_and_traffic_fenced(host: _Host) -> None:
    selected = host.queue()
    host.manager.perform()
    host.control.ready.return_value = NEW
    host.control.reset_mock()
    host.driver.reset_mock()
    host.manager.configure(DEFAULT_POLICY.model_copy(update={"keep_versions": 0, "keep_backups": 1}))
    host.backups.restore.side_effect = [RuntimeError("restore failed"), TimeoutError()]
    job = host.manager.start("rollback", point_id=selected).active
    assert job
    host.manager.perform()
    assert host.backups.restore.call_args_list == [call(host.root / key / "data") for key in (selected, job.id)]
    host.driver.activate.assert_not_called()
    host.control.unfence.assert_not_called()
    host.driver.discard.assert_not_called()
    status = host.restart().status()
    assert status.availability == "recovery_required"
    assert [point.id for point in status.points] == [job.id, selected]
    host.assert_safety_copy(selected)
    host.assert_safety_copy(job.id, NEW)


@pytest.mark.parametrize("prefix", ["stage-", ""])
def test_failed_directory_claim_never_deletes_existing_contents(host: _Host, prefix: str) -> None:
    identity = host.queue()
    existing = host.root / f"{prefix}{identity}"
    existing.mkdir(mode=0o700)
    marker = existing / "existing"
    marker.write_text("untouched")
    host.manager.perform()
    host.control.fence.assert_not_called()
    host.driver.activate.assert_not_called()
    assert marker.read_text() == "untouched"


def _two_points(host: _Host) -> tuple[str, str]:
    host.manager.configure(DEFAULT_POLICY.model_copy(update={"auto_cleanup": False}))
    first = host.queue()
    host.manager.perform()
    host.control.ready.return_value = NEW
    rollback = host.manager.start("rollback", point_id=first).active
    assert rollback
    host.manager.perform()
    host.control.ready.return_value = OLD
    assert [point.id for point in host.manager.status().points if point.can_rollback] == [rollback.id, first]
    return rollback.id, first


def test_missing_newest_directory_cannot_displace_the_only_valid_recovery_point(host: _Host) -> None:
    newest, original = _two_points(host)
    host.storage.drop(newest)
    host.driver.reset_mock()
    host.manager.configure(DEFAULT_POLICY.model_copy(update={"keep_backups": 1}))
    host.manager.start("cleanup")
    host.manager.perform()
    status = host.restart().status()
    assert status.history[0].status == "succeeded"
    assert [point.id for point in status.points] == [original]
    assert status.points[0].can_rollback
    assert status.storage_bytes == status.points[0].size_bytes
    host.driver.discard.assert_not_called()
    host.assert_safety_copy(original)


def test_incomplete_older_point_blocks_cleanup_before_first_deletion(host: _Host) -> None:
    newest, original = _two_points(host)
    (host.root / original / "data" / "snapshot").unlink()
    host.driver.reset_mock()
    host.manager.configure(DEFAULT_POLICY.model_copy(update={"keep_versions": 0, "keep_backups": 1}))
    host.manager.start("cleanup")
    host.manager.perform()
    status = host.restart().status()
    assert status.history[0].status == "failed"
    assert [(point.id, point.can_rollback) for point in status.points] == [(newest, True), (original, False)]
    host.driver.discard.assert_not_called()
    host.assert_safety_copy(newest, NEW)


@pytest.mark.parametrize("problem", ["missing_image", "corrupt_software", "invalid_backup", "mounted_directory"])
def test_invalid_survivor_cannot_evict_an_older_point(
    host: _Host, monkeypatch: pytest.MonkeyPatch, problem: str
) -> None:
    newest, previous = _two_points(host)
    host.manager.configure(DEFAULT_POLICY.model_copy(update={"keep_backups": 1}))
    host.driver.reset_mock()
    if problem == "missing_image":
        host.driver.ensure_available.side_effect = RuntimeError("Removed by an external cleanup")
    elif problem == "corrupt_software":
        (host.root / newest / "software" / "version").write_text("1.24.0")
    elif problem == "invalid_backup":
        host.backups.checksum.side_effect = RuntimeError("Checksum mismatch")
    else:
        monkeypatch.setattr(backups, "_mounts", lambda: {host.root / previous / "data" / "external"})
    host.manager.start("cleanup")
    host.manager.perform()
    assert host.restart().status().history[0].status == "failed"
    host.driver.discard.assert_not_called()
    host.assert_safety_copy(previous)


def test_retry_after_partial_cleanup_releases_remaining_leases(host: _Host, monkeypatch: pytest.MonkeyPatch) -> None:
    newest, previous = _two_points(host)
    host.manager.configure(DEFAULT_POLICY.model_copy(update={"keep_versions": 0, "keep_backups": 1}))
    with monkeypatch.context() as patch:
        patch.setattr(host.storage, "drop", Mock(side_effect=OSError("disk unavailable")))
        host.manager.start("cleanup")
        host.manager.perform()
    assert not (host.root / newest / "software").exists()
    host.assert_safety_copy(previous)
    manager = host.restart()
    assert manager.status().history[0].status == "failed"
    assert all(not point.can_rollback for point in manager.status().points)
    with pytest.raises(Conflict):
        manager.start("rollback", point_id=previous)
    manager.start("cleanup")
    manager.perform()
    result = host.restart().status()
    assert result.history[0].status == "succeeded"
    assert [item.id for item in result.points] == [newest]
    assert (host.root / newest / "data" / "snapshot").is_file()
    assert not (host.root / previous).exists()


def test_retention_failure_cannot_mask_a_successful_replacement(host: _Host, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(host.storage, "prune", Mock(side_effect=OSError("storage unavailable")))
    identity = host.queue()
    host.manager.perform()
    status = host.restart().status()
    assert status.current_version == NEW
    assert status.history[0].status == "succeeded" and status.history[0].cleanup_incomplete
    host.assert_safety_copy(identity)
    host.backups.restore.assert_not_called()


def test_sync_failure_before_recording_a_point_restarts_original_data(
    host: _Host, monkeypatch: pytest.MonkeyPatch
) -> None:
    job = host.queue()
    synced: list[Path] = []

    def interrupted(path: Path) -> None:
        synced.append(path)
        if path == host.root / job:
            raise OSError("cannot persist the recovery directory")

    monkeypatch.setattr(storage, "sync_directory", interrupted)
    host.manager.perform()
    assert synced[0] == host.root / job
    assert host.manager.status().history[0].status == "failed"
    host.driver.activate.assert_called_once_with(host.root / job / "software")
    host.control.verify.assert_called_once_with(OLD)
    host.backups.restore.assert_not_called()
    assert not host.manager.status().points


def test_worker_does_not_abandon_a_new_job_on_release_check_failure(
    host: _Host, monkeypatch: pytest.MonkeyPatch
) -> None:
    stopped = Event()
    manager = host.manager
    perform = manager.perform

    def failed_check(_now: datetime) -> None:
        manager.start("cleanup")
        raise TimeoutError("a concurrent check failed")

    def complete() -> None:
        perform()
        stopped.set()
        manager.wake()

    monkeypatch.setattr(manager, "tick", failed_check)
    monkeypatch.setattr(manager, "perform", complete)
    manager.worker(stopped)
    assert manager.status().history[0].status == "succeeded"
