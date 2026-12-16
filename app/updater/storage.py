"""Retain only recovery material created by this deployment's journal."""

from __future__ import annotations

import shutil
from collections.abc import Callable
from datetime import datetime, timedelta
from pathlib import Path

from app.updater.backups import Backups, require_unmounted, sync_directory, tree_digest
from app.updater.journal import Record, State, private_dir
from app.updater.operations import Driver
from app.updater.protocol import Point
from app.updater.python_driver import PythonDriver


def _bytes(directory: Path) -> int:
    return sum(item.stat().st_size for item in directory.rglob("*") if not item.is_symlink() and item.is_file())


class Storage:
    def __init__(self, root: Path, driver: Driver, backups: Backups) -> None:
        self.root = root
        self.driver = driver
        self.backups = backups

    def size(self, state: State) -> int:
        extra = self.driver.storage() if isinstance(self.driver, PythonDriver) else 0
        return extra + sum(r.software_bytes + r.backup_bytes for r in state.records)

    def point(self, item: Record, state: State, now: datetime) -> Point:
        directory = self.root / item.id
        usable = (
            item.software
            and item.removing is None
            and directory.resolve() == directory
            and now - item.created_at < timedelta(days=state.policy.backup_days)
            and self.driver.available(directory / "software")
            and self.backups.available(directory / "data")
        )
        return Point(
            id=item.id,
            version=item.version,
            created_at=item.created_at,
            size_bytes=item.software_bytes + item.backup_bytes,
            can_rollback=usable,
        )

    def preflight(self, record: Record) -> None:
        if record.removing or not record.software:
            raise RuntimeError("The recovery point has been retired")
        source = self.root / record.id
        private_dir(source)
        private_dir(source / "software")
        private_dir(source / "data")
        if tree_digest(source / "software") != record.software_digest:
            raise RuntimeError("Saved software checksum mismatch")
        self.driver.ensure_available(source / "software")
        if self.driver.captured_version(source / "software") != record.version:
            raise RuntimeError("The saved release version does not match this backup")
        self.backups.validate(source / "data")

    def capture(self, identity: str) -> Path:
        directory = self.root / identity
        software = directory / "software"
        software.mkdir(mode=0o700)
        self.driver.capture(software)
        self.driver.ensure_available(software)
        return software

    def save(self, identity: str, version: str, now: datetime) -> Record:
        directory = self.root / identity
        data = directory / "data"
        data.mkdir(mode=0o700)
        self.backups.save(data)
        # save() has already run the database-specific validation hook.
        if not self.backups.available(data):
            raise RuntimeError("Backup did not produce a recovery manifest")
        # The journal that references this point is committed last. Persist
        # the software snapshot, both child entries and their parent first.
        digest = tree_digest(directory / "software", sync=True)
        sync_directory(directory)
        sync_directory(self.root)
        return Record(
            id=identity,
            version=version,
            created_at=now,
            software_bytes=_bytes(directory / "software"),
            software_digest=digest,
            backup_bytes=_bytes(data),
        )

    def discard(self, directory: Path) -> None:
        if directory.exists():
            private_dir(directory)
            require_unmounted(directory)
            if any(directory.iterdir()):
                self.driver.discard(directory)
            shutil.rmtree(directory)
            sync_directory(directory.parent)

    def drop(self, identity: str) -> None:
        directory = self.root / identity
        if directory.exists():
            private_dir(directory)
            require_unmounted(directory)
            self.discard(directory / "software")
            shutil.rmtree(directory)
            sync_directory(self.root)

    def prune(self, state: State, now: datetime, checkpoint: Callable[[list[Record]], None]) -> list[Record]:
        """Only called in an exclusive job, after verification or explicit cleanup."""
        # Establish the usable inventory before counting slots or deleting any
        # files. A missing newest backup must never evict the last good pair.
        present: list[Record] = []
        for item in state.records:
            directory = self.root / item.id
            try:
                private_dir(directory)
            except FileNotFoundError:
                continue
            require_unmounted(directory)
            if item.removing != "all" and not self.backups.available(directory / "data"):
                raise RuntimeError("Incomplete recovery material")
            if item.software and item.removing is None:
                software = directory / "software"
                if not self.driver.available(software) or tree_digest(software) != item.software_digest:
                    raise RuntimeError("Incomplete software snapshot")
            present.append(item)

        plan: list[Record] = []
        kept: list[Record] = []
        versions: set[str] = set()
        for item in present:
            expired = now - item.created_at >= timedelta(days=state.policy.backup_days)
            if item.removing == "all" or len(kept) >= state.policy.keep_backups or expired:
                plan.append(item.model_copy(update={"removing": "all"}))
                continue
            excess = item.version in versions or len(versions) >= state.policy.keep_versions
            if item.software and (item.removing == "software" or excess):
                plan.append(item.model_copy(update={"removing": "software"}))
                item = item.model_copy(update={"software": False, "software_bytes": 0, "removing": None})
            else:
                plan.append(item)
                if item.software:
                    versions.add(item.version)
            kept.append(item)

        if not any(item.removing for item in plan):
            return kept
        # A manifest alone does not prove the newer copy is usable. Verify
        # the survivors before allowing them to displace the previous ones.
        for item in kept:
            directory = self.root / item.id
            self.backups.checksum(directory / "data")
            if item.software:
                self.driver.ensure_available(directory / "software")
                if self.driver.captured_version(directory / "software") != item.version:
                    raise RuntimeError("Saved release changed")

        # Record intent before releasing leases. A partially completed cleanup
        # can finish on retry without treating a missing file as a usable point.
        checkpoint(plan)
        for item in plan:
            if item.removing == "all":
                self.drop(item.id)
            elif item.removing == "software":
                self.discard(self.root / item.id / "software")
        return kept
