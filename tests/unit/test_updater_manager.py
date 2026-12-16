from __future__ import annotations

import hashlib
import sqlite3
import time
from collections.abc import Iterator
from contextlib import closing
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient

from app.updater import manager, releases
from app.updater.backups import BackupConfig, Backups
from app.updater.journal import Journal
from app.updater.manager import Conflict, Manager
from app.updater.protocol import DEFAULT_POLICY, Policy, Status
from app.updater.server import create_server
from app.updater.storage import Storage

pytestmark = pytest.mark.unit
_INITIAL = "1.27.6"
_NEW = "1.27.7"
_TOKEN = "fixture-token-" + "x" * 36


class _Host:
    """An offline workload backed by a real SQLite file and a synthetic key."""

    def __init__(self, data: Path) -> None:
        self.data = data
        self.current = _INITIAL
        self.target = _NEW
        self.running = True
        self.gated = False
        self.fail: set[str] = set()
        self.trace: list[str] = []

    def step(self, name: str) -> None:
        self.trace.append(name)
        if name in self.fail:
            raise RuntimeError("sensitive host output")

    def stage(self, version: str, artifact: str, directory: Path) -> None:
        self.step("stage")
        assert artifact == "verified"
        (directory / "version").write_text(version)

    def capture(self, directory: Path) -> None:
        self.step("capture")
        (directory / "version").write_text(self.current)

    def captured_version(self, directory: Path) -> str:
        return (directory / "version").read_text()

    def available(self, directory: Path) -> bool:
        return (directory / "version").is_file()

    def ensure_available(self, directory: Path) -> None:
        assert self.available(directory)

    def discard(self, directory: Path) -> None:
        self.step("discard")

    def ready(self) -> str:
        assert self.running
        return self.current

    def fence(self) -> None:
        self.step("fence")
        self.gated = True

    def drain(self, version: str) -> None:
        assert self.gated and self.running and self.current == version
        self.step("drain")

    def resume(self, version: str) -> None:
        assert self.current == version
        self.step("resume")

    def stop(self) -> None:
        self.step("stop")
        assert self.gated
        self.running = False

    def activate(self, directory: Path) -> None:
        assert self.gated and not self.running
        self.current = self.captured_version(directory)
        self.step(f"activate:{self.current}")
        self.running = True
        if self.current == _NEW:
            with closing(sqlite3.connect(self.data / "store.db")) as db, db:
                db.execute("CREATE TABLE IF NOT EXISTS migrated (id INT)")

    def verify(self, version: str) -> None:
        assert self.gated and self.running and self.current == version
        self.step(f"verify:{version}")

    def unfence(self) -> None:
        self.step("unfence")
        assert self.running
        self.gated = False

    def migrated(self) -> bool:
        with closing(sqlite3.connect(self.data / "store.db")) as db:
            return db.execute("SELECT 1 FROM sqlite_master WHERE name='migrated'").fetchone() is not None


@pytest.fixture
def managed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Iterator[tuple[Manager, _Host]]:
    data = tmp_path / "db"
    data.mkdir(mode=0o700)
    key = Fernet.generate_key()
    (data / "encryption.key").write_bytes(key)
    (data / "encryption.key").chmod(0o600)
    with closing(sqlite3.connect(data / "store.db")) as db, db:
        db.execute("CREATE TABLE runtime_sentinels (name TEXT PRIMARY KEY, value TEXT)")
        db.execute(
            "INSERT INTO runtime_sentinels VALUES ('encryption_key_fingerprint', ?)",
            ("sha256:" + hashlib.sha256(key).hexdigest(),),
        )
        db.execute("CREATE TABLE accounts (access_token_encrypted BLOB)")
        db.execute("INSERT INTO accounts VALUES (?)", (Fernet(key).encrypt(b"sample"),))
        db.execute("CREATE TABLE api_key_usage_reservations (status TEXT)")
    host = _Host(data)
    journal = Journal(tmp_path / "state")
    backup = Backups(BackupConfig(mode="sqlite", data_dir=data))
    monkeypatch.setattr(releases, "latest", lambda channel: host.target)
    monkeypatch.setattr(releases, "prepare", lambda version, driver, directory: "verified")
    try:
        yield Manager(journal, "test", "compose", Storage(journal.root, host, backup), host), host
    finally:
        journal.close()


def _install(engine: Manager) -> Status:
    version = engine.check().latest_version
    assert version
    active = engine.start("install", version=version).active
    assert active and active.phase == "checking"
    engine.perform()
    return engine.status()


def test_install_then_rollback_restores_data_and_disables_schedule(managed: tuple[Manager, _Host]) -> None:
    engine, host = managed
    engine.configure(DEFAULT_POLICY.model_copy(update={"auto_update": True}))
    installed = _install(engine)
    assert installed.current_version == _NEW and host.migrated()
    assert host.trace[:7] == ["stage", "capture", "fence", "drain", "stop", "activate:1.27.7", "verify:1.27.7"]
    assert host.trace[7] == "unfence"
    assert len(installed.points) == 1 and installed.points[0].can_rollback
    assert installed.storage_bytes == installed.points[0].size_bytes > 0
    (host.data / "later").write_bytes(b"keep this in the pre-rollback snapshot")
    engine.start("rollback", point_id=installed.points[0].id)
    engine.perform()
    after = engine.status()
    assert after.current_version == _INITIAL and not host.gated and not host.migrated()
    assert not after.policy.auto_update and not (host.data / "later").exists()
    assert [j.status for j in after.history] == ["succeeded", "succeeded"]
    assert [p.can_rollback for p in after.points] == [True, False]
    engine.start("rollback", point_id=after.points[0].id)
    engine.perform()
    assert (host.data / "later").read_bytes().startswith(b"keep")
    assert host.migrated() and engine.status().current_version == _NEW


def test_failed_validation_restores_matching_database_before_unfence(managed: tuple[Manager, _Host]) -> None:
    engine, host = managed
    host.fail.add("verify:1.27.7")
    engine.configure(DEFAULT_POLICY.model_copy(update={"keep_versions": 0}))
    result = _install(engine)
    assert result.history[0].status == "recovered"
    assert host.current == result.current_version == _INITIAL and not host.migrated()
    assert host.trace[-5:] == ["stop", "activate:1.27.6", "verify:1.27.6", "unfence", "discard"]
    assert result.points[0].can_rollback
    assert "sensitive" not in result.model_dump_json()


@pytest.mark.parametrize("failure", ["stop", "unfence", "activate:1.27.6"])
def test_ambiguous_recovery_blocks_every_other_change(managed: tuple[Manager, _Host], failure: str) -> None:
    engine, host = managed
    host.fail.add(failure)
    if failure == "activate:1.27.6":
        host.fail.add("verify:1.27.7")
    result = _install(engine)
    assert result.availability == result.history[0].status == "recovery_required" and host.gated
    for action in (lambda: engine.start("cleanup"), lambda: engine.configure(DEFAULT_POLICY), engine.check):
        with pytest.raises(Conflict):
            action()
    if failure == "unfence":
        assert host.current == _NEW and host.migrated()
        engine.reconcile(_NEW)
        assert engine.status().availability == "ready"


@pytest.mark.parametrize("failure", ["stage", "capture", "drain", "reservations"])
def test_pre_migration_failure_resumes_old_service(managed: tuple[Manager, _Host], failure: str) -> None:
    engine, host = managed
    host.fail.add(failure)
    if failure == "reservations":
        with closing(sqlite3.connect(host.data / "store.db")) as db, db:
            db.execute("INSERT INTO api_key_usage_reservations VALUES ('settling')")
    result = _install(engine)
    assert result.history[0].status == "failed" and not result.points
    assert host.current == _INITIAL and host.running and not host.gated
    assert "activate:1.27.7" not in host.trace


def test_backup_retention_and_old_version_cleanup_are_independent(managed: tuple[Manager, _Host]) -> None:
    engine, host = managed
    installed = _install(engine)
    old = installed.points[0]
    outside = host.data.parent / "foreign"
    outside.write_text("safe")
    engine.configure(DEFAULT_POLICY.model_copy(update={"keep_versions": 0}))
    engine.start("cleanup")
    engine.perform()
    now = engine.status()
    assert not now.points[0].can_rollback and 0 < now.storage_bytes < old.size_bytes
    assert (engine.journal.root / old.id / "data").exists()
    with pytest.raises(Conflict):
        engine.start("rollback", point_id=old.id)
    assert outside.read_text() == "safe"


def test_expired_point_is_unavailable_before_cleanup(
    managed: tuple[Manager, _Host], monkeypatch: pytest.MonkeyPatch
) -> None:
    engine, _ = managed
    point = _install(engine).points[0]
    monkeypatch.setattr(manager, "_now", lambda: point.created_at + timedelta(days=8))
    assert not engine.status().points[0].can_rollback
    engine.start("cleanup")
    engine.perform()
    assert engine.status().points == [] and not (engine.journal.root / point.id).exists()


def test_daily_schedule_survives_process_restart(managed: tuple[Manager, _Host]) -> None:
    engine, host = managed
    at = datetime(2026, 12, 16, 2, 30, 15, tzinfo=UTC)
    engine.tick(at)
    assert not engine.status().active
    policy = Policy.model_validate({**DEFAULT_POLICY.model_dump(), "schedule_utc": "02:30", "auto_update": True})
    engine.configure(policy)
    engine.tick(at - timedelta(minutes=1))
    assert not engine.status().active
    engine.tick(at)
    assert engine.status().active
    with pytest.raises(Conflict):
        engine.start("cleanup")
    engine.perform()
    again = Manager(engine.journal, "test", "compose", engine.storage, host)
    again.tick(at + timedelta(seconds=15))
    assert not again.status().active and again.status().policy == policy
    assert len(again.status().history) == 1
    assert host.trace.count("drain") == 1


def test_changed_release_or_channel_cannot_install_stale_selection(managed: tuple[Manager, _Host]) -> None:
    engine, host = managed
    engine.check()
    engine.configure(DEFAULT_POLICY.model_copy(update={"channel": "beta"}))
    with pytest.raises(Conflict):
        engine.start("install", version=_NEW)
    host.target = "1.27.7-beta.2"
    engine.check()
    engine.start("install", version=host.target)
    host.target = "1.27.7-beta.3"
    engine.perform()
    assert engine.status().history[0].status == "failed"
    assert not host.trace and not host.migrated()


def test_private_api_guards_and_completes_a_background_update(managed: tuple[Manager, _Host]) -> None:
    engine, host = managed
    with TestClient(create_server(engine, _TOKEN)) as client:
        assert client.get("/updates").status_code == 401
        client.headers["Authorization"] = "Bearer " + _TOKEN
        assert client.get("/openapi.json").status_code == 404
        assert client.get("/updates?url=https://invalid.example").status_code == 400
        assert client.post("/updates/check", json={"host": "arbitrary"}).status_code == 422
        assert client.post("/updates/cleanup", json={"confirm": 1}).status_code == 422
        assert client.post("/updates/rollback", json={"pointId": "../", "confirmDataLoss": True}).status_code == 422
        assert client.post("/updates/check", json={}).json()["updateAvailable"]
        assert client.post("/updates/install", json={"version": "1.28.1"}).status_code == 409
        assert client.post("/updates/install", json={"version": _NEW}).json()["active"]["status"] == "running"
        deadline = time.monotonic() + 8
        while time.monotonic() < deadline:
            status = client.get("/updates").json()
            if status["history"]:
                break
            time.sleep(0.02)
        assert status["history"][0]["status"] == "succeeded" and host.migrated()
        assert status["points"][0]["canRollback"] is True
