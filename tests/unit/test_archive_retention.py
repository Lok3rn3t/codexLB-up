from __future__ import annotations

import asyncio
import os
import subprocess
import sys
import threading
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest

from app.core import conversation_archive
from app.core.retention import archive, job, scheduler
from app.modules.conversation_archive import service

pytestmark = pytest.mark.unit
NOW = datetime(2026, 12, 27, 16, 20, tzinfo=UTC)
MIB = 1024 * 1024


def _file(directory: Path, name: str, size: int = 8) -> Path:
    path = directory / name
    with path.open("wb") as handle:
        handle.truncate(size)
    return path


def test_default_prunes_only_complete_utc_buckets_and_preview_is_read_only(tmp_path, monkeypatch):
    expired = {"2026-12-13T15.jsonl.gz", "2026-12-12.jsonl"}
    retained = {
        "2026-12-13T16.jsonl.gz",
        "2026-12-13.jsonl",
        "2026-12-27T16.jsonl.gz",
        "2026-12-28T02.jsonl.gz",
        "2026-02-30T03.jsonl",
        "2026-01-01T24.jsonl",
        "2026-01-01T01.jsonl.gz.corrupt-20260201T000000Z",
        ".2026-01-01T01.jsonl.gz.recovered-0",
        "2026-1-1T1.jsonl",
        "other.jsonl.gz",
        "store.db",
        "encryption.key",
    }
    for name in expired | retained:
        _file(tmp_path, name)
    nested = tmp_path / "2026-01-02.jsonl"
    nested.mkdir()
    child = _file(nested, "2026-01-01.jsonl")
    monkeypatch.setattr(Path, "open", lambda *_a, **_kw: pytest.fail("must not read payloads"))
    preview = archive.sweep_archive(tmp_path, archive.ArchiveLimits(), now=NOW)
    assert preview == archive.ArchiveReport(5, 40, 2, 16)
    assert all((tmp_path / name).exists() for name in expired)
    assert archive.sweep_archive(tmp_path, archive.ArchiveLimits(), now=NOW, apply=True) == preview
    assert {path.name for path in tmp_path.iterdir()} == retained | {nested.name}
    assert child.exists()
    assert archive.sweep_archive(tmp_path, archive.ArchiveLimits(), now=NOW, apply=True).removed_files == 0


def test_size_budget_charges_open_files_and_removes_oldest_first(tmp_path):
    latest = _file(tmp_path, "2026-12-27T15.jsonl.gz", MIB)
    expired = _file(tmp_path, "2026-01-01.jsonl.gz", 1)
    oldest = _file(tmp_path, "2026-12-26T07.jsonl", MIB)
    active = _file(tmp_path, "2026-12-27T16.jsonl.gz", MIB)
    daily = _file(tmp_path, "2026-12-27.jsonl", 0)
    future = _file(tmp_path, "2030-01-01T00.jsonl.gz", 8 * MIB)
    result = archive.sweep_archive(tmp_path, archive.ArchiveLimits(14, 2), now=NOW, apply=True)
    assert result.removed_bytes == MIB + 1
    assert not oldest.exists() and not expired.exists()
    assert latest.exists() and active.exists() and daily.exists() and future.exists()
    active.write_bytes(b"x" * (MIB + 1))
    result = archive.sweep_archive(tmp_path, archive.ArchiveLimits(0, 1), now=NOW, apply=True)
    assert result.removed_files == 1
    assert active.exists() and daily.exists() and future.exists()


def test_links_and_missing_directories_are_safe(tmp_path):
    missing = tmp_path / "absent"
    assert archive.sweep_archive(missing, archive.ArchiveLimits(), apply=True) == archive.ArchiveReport()
    assert not missing.exists()
    unrelated = _file(tmp_path, "data")
    alias = tmp_path / "2025-01-01.jsonl.gz"
    os.link(unrelated, alias)
    assert archive.sweep_archive(tmp_path, archive.ArchiveLimits(), now=NOW, apply=True).total_files == 0
    assert alias.exists() and unrelated.exists()


def test_symlinks_are_ignored(tmp_path):
    body = _file(tmp_path, "private")
    link = tmp_path / "2025-01-01T00.jsonl.gz"
    try:
        link.symlink_to(body)
    except OSError:
        pytest.skip("Symlink creation is unavailable")
    assert archive.sweep_archive(tmp_path, archive.ArchiveLimits(), now=NOW, apply=True).total_files == 0
    assert link.is_symlink() and body.exists()


def test_changed_and_inaccessible_files_do_not_evict_newer_files(tmp_path, monkeypatch):
    denied, changed, latest = [_file(tmp_path, f"2026-12-26T0{i}.jsonl", MIB) for i in range(3)]
    unlink = Path.unlink

    def fail_one(path: Path):
        if path == denied:
            changed.write_bytes(b"new")
            raise PermissionError
        unlink(path)

    monkeypatch.setattr(Path, "unlink", fail_one)
    report = archive.sweep_archive(tmp_path, archive.ArchiveLimits(0, 1), now=NOW, apply=True)
    assert report.errors == 1 and report.removed_files == 0
    assert denied.exists() and changed.read_bytes() == b"new" and latest.exists()


def test_replaced_directory_is_skipped_even_when_the_same_file_moves_with_it(tmp_path, monkeypatch):
    directory = tmp_path / "archive"
    directory.mkdir()
    previous = tmp_path / "previous"
    path = _file(directory, "2020-01-01.jsonl.gz")
    lstat = Path.lstat
    calls = 0

    def replace_directory(target: Path):
        nonlocal calls
        if target == path:
            calls += 1
            if calls == 2:
                directory.rename(previous)
                directory.mkdir()
                (previous / path.name).rename(path)
        return lstat(target)

    monkeypatch.setattr(Path, "lstat", replace_directory)
    report = archive.sweep_archive(directory, archive.ArchiveLimits(), now=NOW, apply=True)
    assert previous.is_dir() and path.exists()
    assert report.total_files == 1 and report.removed_files == 0


def test_pending_path_is_registered_before_serialization_and_released_after_failure(tmp_path, monkeypatch):
    path = _file(tmp_path, "2020-01-01T00.jsonl.gz")
    monkeypatch.setattr(
        conversation_archive, "get_settings", lambda: SimpleNamespace(conversation_archive_dir=tmp_path)
    )
    monkeypatch.setattr(conversation_archive, "_archive_path", lambda: path)

    def reject_record(_record):
        assert conversation_archive.review_archive(archive.ArchiveLimits(), apply=True).removed_files == 0
        raise ValueError("Cannot encode record")

    monkeypatch.setattr(conversation_archive, "_serialized_record_size", reject_record)
    with pytest.raises(ValueError, match="Cannot encode record"):
        conversation_archive._enqueue_record({"test": True})
    assert path.exists()
    assert conversation_archive.review_archive(archive.ArchiveLimits(), apply=True).removed_files == 1


def test_queued_write_protects_previous_hour_until_writer_finishes(tmp_path, monkeypatch):
    path = _file(tmp_path, "2020-12-01T00.jsonl.gz", 0)
    monkeypatch.setattr(
        conversation_archive, "get_settings", lambda: SimpleNamespace(conversation_archive_dir=tmp_path)
    )
    started, release = threading.Event(), threading.Event()
    original_append = conversation_archive._append_records

    def slow_writer(batch):
        started.set()
        assert release.wait(10)
        original_append(batch)

    monkeypatch.setattr(conversation_archive, "_append_records", slow_writer)
    monkeypatch.setattr(conversation_archive, "_archive_path", lambda: path)
    conversation_archive._enqueue_record({"test": True})
    try:
        assert started.wait(5)
        assert conversation_archive.review_archive(archive.ArchiveLimits(), apply=True).removed_files == 0
        assert path.exists()
    finally:
        release.set()
        conversation_archive.flush_archive_writer()
    assert conversation_archive.review_archive(archive.ArchiveLimits(), apply=True).removed_files == 1


def test_disappearing_file_does_not_break_lookup(tmp_path, monkeypatch):
    gone = tmp_path / "2026-12-01T01.jsonl.gz"
    other = tmp_path / "2026-12-01T02.jsonl"
    other.write_text('{"request_id": "keep"}\n')
    monkeypatch.setattr(service, "_archive_paths_for_lookup", lambda **_kw: [gone, other])
    assert service.read_archive_records(filename=None, request_id="keep", limit=1, offset=0).total == 1
    with pytest.raises(service.ConversationArchiveNotFoundError):
        service.read_archive_records(filename=gone.name, limit=1, offset=0)


def test_standalone_cleanup_requires_explicit_apply(tmp_path):
    old = _file(tmp_path, "2020-02-03T00.jsonl.gz")
    command = [sys.executable, "-I", "-S", archive.__file__, str(tmp_path)]
    preview = subprocess.run(command, check=True, text=True, capture_output=True)
    assert old.exists() and "Would remove 1 of 1" in preview.stdout
    assert subprocess.run([*command, "--days", "-1", "--apply"], capture_output=True).returncode != 0
    assert old.exists()
    subprocess.run([*command, "--apply"], check=True)
    assert not old.exists()


@pytest.mark.asyncio
async def test_replica_loop_recovers_after_failure_and_joins_worker(tmp_path, monkeypatch):
    old = _file(tmp_path, "2020-01-01.jsonl.gz")
    policy = SimpleNamespace(conversation_archive_retention_days=None, conversation_archive_max_mib=None)
    get = AsyncMock(side_effect=[RuntimeError("settings unavailable"), policy])
    monkeypatch.setattr(job, "get_settings_cache", lambda: SimpleNamespace(get=get))
    monkeypatch.setattr(
        conversation_archive, "get_settings", lambda: SimpleNamespace(conversation_archive_dir=tmp_path)
    )
    lease = AsyncMock()
    monkeypatch.setattr(scheduler, "_get_leader_election", lambda: SimpleNamespace(run_if_leader=lease))
    monkeypatch.setattr(scheduler, "ARCHIVE_INTERVAL_SECONDS", 0.01)
    loop = asyncio.get_running_loop()
    started = asyncio.Event()
    release = threading.Event()
    sweep = job.review_archive

    def blocked(*args, **kwargs):
        assert threading.current_thread() is not threading.main_thread()
        loop.call_soon_threadsafe(started.set)
        assert release.wait(5)
        return sweep(*args, **kwargs)

    monkeypatch.setattr(job, "review_archive", blocked)
    worker = scheduler.build_data_retention_scheduler()
    await worker.start()
    await worker.start()
    try:
        await asyncio.wait_for(started.wait(), 5)
        stopping = asyncio.create_task(worker.stop())
        await asyncio.sleep(0)
        assert not stopping.done() and old.exists()
    finally:
        release.set()
    await asyncio.wait_for(stopping, 5)
    assert not old.exists() and worker._archive_task is None
    assert get.await_count == 2 and lease.await_count == 1
