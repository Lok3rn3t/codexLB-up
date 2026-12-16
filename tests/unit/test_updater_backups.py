from __future__ import annotations

import hashlib
import os
import sqlite3
import sys
from contextlib import closing
from pathlib import Path

import pytest
from cryptography.fernet import Fernet
from pydantic import ValidationError

from app.updater import backups
from app.updater.backups import BackupConfig, Backups

pytestmark = pytest.mark.unit


def _private(path: Path) -> Path:
    path.mkdir(mode=0o700)
    return path


def _store(base: Path) -> Backups:
    data = _private(base / "data")
    config = _private(base / "settings")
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
        db.execute("INSERT INTO accounts VALUES (?)", (Fernet(key).encrypt(b"synthetic"),))
        db.execute("CREATE TABLE api_key_usage_reservations (status TEXT)")
        db.execute("INSERT INTO api_key_usage_reservations VALUES ('finalized'), ('failed'), ('released')")
    return Backups(BackupConfig(mode="sqlite", data_dir=data, config_dir=config))


def test_offline_snapshot_restores_entire_trees_even_after_broken_migration(tmp_path: Path) -> None:
    manager = _store(tmp_path)
    data, config = tmp_path / "data", tmp_path / "settings"
    point = _private(tmp_path / "point")
    archive = _private(data / "archive")
    (archive / "saved").write_bytes(b"one")
    (config / "settings.toml").write_bytes(b"initial")
    _private(config / "empty")
    key = (data / "encryption.key").read_bytes()
    assert not manager.available(point)
    manager.save(point)
    assert manager.available(point)
    manager.validate(point)
    (data / "encryption.key").unlink()
    (data / "store.db").write_bytes(b"bad migration")
    (data / "store.db-wal").write_bytes(b"abandoned")
    (archive / "saved").write_bytes(b"two")
    (config / "empty").rmdir()
    (config / "new").write_bytes(b"post-update")
    manager.restore(point)
    assert (data / "encryption.key").read_bytes() == key
    if os.name == "posix":
        assert (data / "encryption.key").stat().st_mode & 0o777 == 0o600
    assert (archive / "saved").read_bytes() == b"one"
    assert not (data / "store.db-wal").exists()
    with closing(sqlite3.connect(data / "store.db")) as db:
        assert Fernet(key).decrypt(db.execute("SELECT * FROM accounts").fetchone()[0]) == b"synthetic"
    assert (config / "settings.toml").read_bytes() == b"initial"
    assert (config / "empty").is_dir()
    assert not (config / "new").exists()
    manager.validate(point)
    assert not list(tmp_path.glob(".codex-lb-restore-*"))


def test_committed_wal_is_consolidated_on_copy_only(tmp_path: Path) -> None:
    manager = _store(tmp_path)
    data = tmp_path / "data"
    point = _private(tmp_path / "point")
    with closing(sqlite3.connect(data / "store.db")) as db:
        assert db.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        db.execute("CREATE TABLE checkpoint_test (value INTEGER)")
        db.execute("INSERT INTO checkpoint_test VALUES (42)")
        db.commit()
        wal = (data / "store.db-wal").read_bytes()
        manager.save(point)
        assert (data / "store.db-wal").read_bytes() == wal
    manager.restore(point)
    with closing(sqlite3.connect(data / "store.db")) as restored:
        assert restored.execute("SELECT * FROM checkpoint_test").fetchone() == (42,)


@pytest.mark.parametrize("status", ["reserved", "settling", "unknown", None])
def test_unsettled_credit_reservations_block_backup(tmp_path: Path, status: str | None) -> None:
    manager = _store(tmp_path)
    point = _private(tmp_path / "point")
    with closing(sqlite3.connect(tmp_path / "data/store.db")) as db, db:
        db.execute("INSERT INTO api_key_usage_reservations VALUES (?)", (status,))
    with pytest.raises(RuntimeError, match="reservations"):
        manager.save(point)
    assert not manager.available(point)


@pytest.mark.parametrize("defect", ["missing", "corrupt", "wrong-key", "missing-sentinel", "invalid-token"])
def test_backup_refuses_unusable_database_or_key(tmp_path: Path, defect: str) -> None:
    manager = _store(tmp_path)
    point = _private(tmp_path / "point")
    data = tmp_path / "data"
    if defect == "missing":
        (data / "encryption.key").unlink()
    elif defect == "corrupt":
        (data / "store.db").write_bytes(b"broken")
    elif defect == "wrong-key":
        (data / "encryption.key").write_bytes(Fernet.generate_key())
    else:
        with closing(sqlite3.connect(data / "store.db")) as db, db:
            if defect == "missing-sentinel":
                db.execute("DELETE FROM runtime_sentinels")
            else:
                db.execute("UPDATE accounts SET access_token_encrypted = ?", (b"invalid",))
    with pytest.raises(RuntimeError):
        manager.save(point)
    assert not manager.available(point)


@pytest.mark.parametrize("target", ["data/store.db", "data/encryption.key", "config/extra"])
def test_checksum_failure_precedes_any_live_change(tmp_path: Path, target: str) -> None:
    manager = _store(tmp_path)
    point = _private(tmp_path / "point")
    manager.save(point)
    (point / "payload" / target).write_bytes(b"modified")
    live = tmp_path / "data/store.db"
    live.write_bytes(b"live")
    with pytest.raises(RuntimeError, match="checksum"):
        manager.restore(point)
    assert live.read_bytes() == b"live"


def test_recovery_point_is_bound_to_layout_and_never_overwritten(tmp_path: Path) -> None:
    manager = _store(tmp_path)
    point = _private(tmp_path / "point")
    manager.save(point)
    with pytest.raises(RuntimeError, match="empty"):
        manager.save(point)
    other = Backups(BackupConfig(mode="sqlite", data_dir=tmp_path / "elsewhere"))
    assert not other.available(point)
    with pytest.raises(RuntimeError):
        other.restore(point)
    (point / "snapshot.sha256").write_text("invalid", encoding="ascii")
    assert not manager.available(point)


def test_invalid_layouts_and_state_overlap_are_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        BackupConfig(mode="sqlite", data_dir=Path("relative"))
    with pytest.raises(ValidationError):
        BackupConfig(mode="sqlite", data_dir=tmp_path / ".." / "data")
    with pytest.raises(ValidationError):
        BackupConfig(mode="sqlite", data_dir=tmp_path, config_dir=tmp_path / "nested")
    with pytest.raises(ValidationError):
        BackupConfig(mode="sqlite", data_dir=tmp_path, database_name="../db")
    with pytest.raises(ValidationError):
        BackupConfig(mode="sqlite", data_dir=tmp_path, key_name="store.db-wal")
    with pytest.raises(ValidationError):
        BackupConfig(mode="hooks", save_argv=("echo",))
    with pytest.raises(ValidationError):
        BackupConfig.model_validate({"mode": "sqlite", "data_dir": tmp_path, "command": "ignored"})
    manager = _store(tmp_path)
    for path in (tmp_path / "data", tmp_path, tmp_path / "settings/state", tmp_path / "data/state"):
        with pytest.raises(RuntimeError, match="overlap"):
            manager.check_state_dir(path)
    with pytest.raises(RuntimeError):
        manager.save(_private(tmp_path / "data/point"))


def test_hard_links_are_rejected_on_save_and_live_restore(tmp_path: Path) -> None:
    manager = _store(tmp_path)
    outside = tmp_path / "outside"
    outside.write_bytes(b"outside")
    link = tmp_path / "data/link"
    link.hardlink_to(outside)
    with pytest.raises(RuntimeError):
        manager.save(_private(tmp_path / "failed"))
    link.unlink()
    point = _private(tmp_path / "point")
    manager.save(point)
    link.hardlink_to(outside)
    with pytest.raises(RuntimeError):
        manager.restore(point)
    assert outside.read_bytes() == b"outside"
    assert link.exists()


@pytest.mark.skipif(os.name != "posix", reason="POSIX permission and special file checks")
def test_unsafe_paths_and_objects_are_rejected(tmp_path: Path) -> None:
    manager = _store(tmp_path)
    point = _private(tmp_path / "point")
    point.chmod(0o755)
    with pytest.raises(RuntimeError):
        manager.save(point)
    point.chmod(0o700)
    link = tmp_path / "alias"
    link.symlink_to(tmp_path, target_is_directory=True)
    with pytest.raises(RuntimeError):
        manager.save(link / "point")
    nested = tmp_path / "data/nested"
    nested.symlink_to(tmp_path / "outside")
    with pytest.raises(RuntimeError):
        manager.save(_private(tmp_path / "symlink"))
    nested.unlink()
    if os.name == "posix":
        os.mkfifo(nested)
    with pytest.raises(RuntimeError):
        manager.save(_private(tmp_path / "pipe"))
    nested.unlink()
    manager.save(point)
    nested.symlink_to(tmp_path / "outside")
    with pytest.raises(RuntimeError):
        manager.restore(point)
    assert nested.is_symlink()


def test_second_tree_swap_failure_reverts_first_tree(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    manager = _store(tmp_path)
    point = _private(tmp_path / "point")
    (tmp_path / "settings/defaults").write_bytes(b"before")
    manager.save(point)
    data = tmp_path / "data"
    config = tmp_path / "settings"
    (data / "after").write_bytes(b"database")
    (config / "after").write_bytes(b"configuration")
    original = Path.rename

    def fail_new(path: Path, dest: Path) -> Path:
        if path.parent.name == "new" and dest.parent == config:
            raise OSError
        return original(path, dest)

    monkeypatch.setattr(Path, "rename", fail_new)
    with pytest.raises(RuntimeError):
        manager.restore(point)
    assert (data / "after").read_bytes() == b"database"
    assert (config / "after").read_bytes() == b"configuration"
    assert manager.available(point)
    assert not list(tmp_path.rglob(".codex-lb-restore-*"))


@pytest.mark.parametrize("application", [1000, 10001])
def test_dedicated_data_owner_never_authorizes_other_uids(tmp_path: Path, application: int) -> None:
    config = BackupConfig(mode="sqlite", data_dir=tmp_path / "data", data_owner_uid=application)
    assert backups._owner_matches(application, 0, config.data_owner_uid)
    assert not backups._owner_matches(application, 0, None)
    assert not backups._owner_matches(0, 0, config.data_owner_uid)
    assert not backups._owner_matches(application + 1, 0, config.data_owner_uid)
    with pytest.raises(ValidationError):
        BackupConfig(mode="sqlite", data_dir=tmp_path, data_owner_uid=0)


def test_state_alias_is_refused_before_copying(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    manager = _store(tmp_path)
    alias = _private(tmp_path / "bind")
    original = backups._entry

    def entry(path: Path, *, directory: bool | None = None) -> os.stat_result:
        return original(tmp_path / "data" if path == alias else path, directory=directory)

    monkeypatch.setattr(backups, "_entry", entry)
    with pytest.raises(RuntimeError, match="overlap"):
        manager.check_state_dir(alias / "state")


@pytest.mark.skipif(os.name != "posix", reason="POSIX file ownership")
def test_storage_uid_is_preserved_without_changing_operator_state(tmp_path: Path) -> None:
    if os.name == "posix":
        data = tmp_path / "data"
        manager = _store(tmp_path)
        owner = os.geteuid() or 10001
        if os.geteuid() == 0:
            for entry in [data, *data.iterdir()]:
                os.chown(entry, owner, -1)
        cfg = manager.config.model_copy(update={"data_owner_uid": owner})
        point = _private(tmp_path / "point")
        with pytest.raises(RuntimeError):
            Backups(cfg.model_copy(update={"data_owner_uid": owner + 1})).save(_private(tmp_path / "invalid"))
        Backups(cfg).save(point)
        Backups(cfg).restore(point)
        assert (data / "encryption.key").stat().st_uid == owner
        assert (data / "store.db").stat().st_uid == owner
        assert point.stat().st_uid == os.geteuid()
        assert (point / "snapshot.sha256").stat().st_uid == os.geteuid()


def test_mounted_roots_keep_their_identity_and_nested_mounts_are_rejected(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    manager = _store(tmp_path)
    data, config = tmp_path / "data", tmp_path / "settings"
    roots = {data, config}
    identities = {root: root.stat().st_ino for root in roots}
    monkeypatch.setattr(backups, "_mounts", lambda: roots)
    monkeypatch.setattr(Path, "is_mount", lambda path: path in roots)
    point = _private(tmp_path / "point")
    manager.save(point)
    (data / "store.db").write_bytes(b"broken")
    (config / "new").write_bytes(b"remove")
    manager.restore(point)
    assert {root: root.stat().st_ino for root in roots} == identities
    assert not (config / "new").exists()
    nested = _private(data / "nested")
    roots.add(nested)
    with pytest.raises(RuntimeError):
        manager.restore(point)
    with pytest.raises(RuntimeError):
        manager.save(_private(tmp_path / "rejected"))
    assert nested.exists()


def test_interrupted_staging_is_never_replaced_or_backed_up(tmp_path: Path) -> None:
    manager = _store(tmp_path)
    point = _private(tmp_path / "point")
    manager.save(point)
    debris = _private(tmp_path / "data/.codex-lb-restore-interrupted")
    with pytest.raises(RuntimeError, match="Interrupted"):
        manager.restore(point)
    with pytest.raises(RuntimeError, match="Interrupted"):
        manager.save(_private(tmp_path / "second"))
    assert debris.is_dir()


def _hooks(tmp_path: Path, *, validation: str = "validate", timeout: int = 30) -> Backups:
    script = tmp_path / "operator hook.py"
    script.write_text(
        """
import os, sys, time
from pathlib import Path
action, directory = sys.argv[1:]
assert "CODEX_LB_API_KEY" not in os.environ
assert "PGPASSWORD" not in os.environ
assert not sys.stdin.read()
point = Path(directory) / "snapshot"
trace = Path(__file__).with_suffix(".log")
with trace.open("a", encoding="ascii") as log:
    log.write(action + "\\n")
if action == "save":
    point.write_bytes(b"external")
elif action == "validate":
    assert point.read_bytes() == b"external"
elif action == "modify":
    point.write_bytes(b"unexpected")
elif action == "restore":
    trace.with_suffix(".restored").write_bytes(point.read_bytes())
elif action == "stall":
    time.sleep(20)
else:
    raise RuntimeError("do-not-disclose")
""",
        encoding="utf-8",
    )
    if os.name == "posix":
        script.write_text(f"#!{sys.executable}\n" + script.read_text(encoding="utf-8"), encoding="utf-8")
        script.chmod(0o700)
        base = (str(script),)
    else:
        base = (str(Path(sys.executable).resolve()), "-I", "-B", str(script))
    return Backups(
        BackupConfig(
            mode="hooks",
            save_argv=(*base, "save"),
            validate_argv=(*base, validation),
            restore_argv=(*base, "restore"),
            timeout_seconds=timeout,
        )
    )


def test_hooks_are_isolated_and_validation_runs_before_restore(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CODEX_LB_API_KEY", "private")
    monkeypatch.setenv("PGPASSWORD", "also-private")
    manager = _hooks(tmp_path)
    point = _private(tmp_path / "recovery point")
    trace = tmp_path / "operator hook.log"
    manager.save(point)
    assert manager.available(point)
    assert trace.read_text().splitlines() == ["save", "validate"]
    manager.restore(point)
    assert trace.read_text().splitlines() == ["save", "validate", "validate", "restore"]
    assert trace.with_suffix(".restored").read_bytes() == b"external"
    (point / "payload/snapshot").write_bytes(b"tampered")
    with pytest.raises(RuntimeError, match="checksum"):
        manager.restore(point)
    assert trace.read_text().splitlines() == ["save", "validate", "validate", "restore"]


@pytest.mark.parametrize("validation", ["modify", "fail", "stall"])
def test_failed_validation_never_publishes_or_discloses_output(
    tmp_path: Path, validation: str, capfd: pytest.CaptureFixture[str]
) -> None:
    manager = _hooks(tmp_path, validation=validation, timeout=1 if validation == "stall" else 30)
    point = _private(tmp_path / "point")
    with pytest.raises(RuntimeError) as exc:
        manager.save(point)
    assert not manager.available(point)
    assert "do-not-disclose" not in str(exc.value) + str(capfd.readouterr())
    if validation == "stall":
        assert "timed out" in str(exc.value)


def test_missing_hook_is_detected_before_save(tmp_path: Path) -> None:
    manager = _hooks(tmp_path)
    missing = (str(tmp_path / "missing"),)
    broken = Backups(manager.config.model_copy(update={"restore_argv": missing}))
    with pytest.raises(RuntimeError):
        broken.save(_private(tmp_path / "point"))
    assert not (tmp_path / "operator hook.log").exists()
