"""Offline, operator-owned recovery points. The caller must stop and fence all writers."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import sqlite3
import stat
import subprocess
import sys
import tempfile
from collections.abc import Generator, Iterator
from contextlib import closing, contextmanager
from pathlib import Path
from typing import Literal, Self

from cryptography.fernet import Fernet, InvalidToken
from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.updater.artifacts import require
from app.updater.commands import run_hook

_NAME = r"^[A-Za-z0-9_][A-Za-z0-9_.-]{0,127}$"
_MANIFEST = "snapshot.sha256"
_PAYLOAD = "payload"
_SIDECARS = ("-wal", "-shm", "-journal")
_STAGE = ".codex-lb-restore-"
_INVALID = "Invalid or unsafe recovery point"


def _disjoint(first: Path, second: Path) -> bool:
    return not (first.is_relative_to(second) or second.is_relative_to(first))


def _absolute(path: Path) -> bool:
    return path.is_absolute() and path != path.parent and ".." not in path.parts and not path.drive.startswith("\\\\")


class BackupConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)

    mode: Literal["sqlite", "hooks"]
    data_dir: Path | None = None
    data_owner_uid: int | None = Field(default=None, strict=True, ge=1, le=2**31 - 1)
    config_dir: Path | None = None
    database_name: str = Field(default="store.db", pattern=_NAME)
    key_name: str = Field(default="encryption.key", pattern=_NAME)
    save_argv: tuple[str, ...] = Field(default=(), repr=False)
    validate_argv: tuple[str, ...] = Field(default=(), repr=False)
    restore_argv: tuple[str, ...] = Field(default=(), repr=False)
    timeout_seconds: int = Field(default=600, strict=True, ge=1, le=86400)

    @model_validator(mode="after")
    def _layout(self) -> Self:
        commands = (self.save_argv, self.validate_argv, self.restore_argv)
        if self.mode == "sqlite":
            if any(commands) or self.data_dir is None or not _absolute(self.data_dir):
                raise ValueError("SQLite requires an absolute data directory and no hooks")
            if self.config_dir and (not _absolute(self.config_dir) or not _disjoint(self.config_dir, self.data_dir)):
                raise ValueError("The optional configuration directory must be separate")
            if Path(self.key_name) in {Path(self.database_name + suffix) for suffix in ("", *_SIDECARS)}:
                raise ValueError("Database and key files must be distinct")
            if os.name == "nt" and any(os.path.isreserved(name) for name in (self.database_name, self.key_name)):
                raise ValueError("Use regular local database and key names")
        else:
            if (
                self.data_dir
                or self.data_owner_uid is not None
                or self.config_dir
                or self.database_name != "store.db"
                or self.key_name != "encryption.key"
            ):
                raise ValueError("External hooks own all storage paths")
            for argv in commands:
                if not argv or not _absolute(Path(argv[0])) or any(not arg or "\0" in arg for arg in argv):
                    raise ValueError("Each storage hook requires a local absolute executable and fixed arguments")
                if os.name == "nt" and Path(argv[0]).suffix.lower() != ".exe":
                    raise ValueError("Windows hooks require a native executable")
        return self


@contextmanager
def _checked() -> Generator[None]:
    try:
        yield
    except (OSError, sqlite3.Error, ValueError, InvalidToken, RecursionError):
        raise RuntimeError(_INVALID) from None


def _entry(path: Path, *, directory: bool | None = None) -> os.stat_result:
    info = path.lstat()
    is_dir = stat.S_ISDIR(info.st_mode)
    require(not getattr(info, "st_file_attributes", 0) & stat.FILE_ATTRIBUTE_REPARSE_POINT, _INVALID)
    require(is_dir or (stat.S_ISREG(info.st_mode) and info.st_nlink == 1), _INVALID)
    require(directory is None or is_dir == directory, _INVALID)
    return info


def _owner_matches(uid: int, updater_uid: int, owner_uid: int | None) -> bool:
    return uid == owner_uid if owner_uid is not None else uid in (0, updater_uid)


def _distinct_roots(roots: tuple[Path, ...]) -> None:
    """Detect aliases where separate absolute paths actually share a storage root."""
    identities: dict[Path, tuple[int, int]] = {}
    for root in roots:
        for part in (*reversed(root.parents), root):
            if part in identities:
                continue
            try:
                info = _entry(part, directory=True)
            except FileNotFoundError:
                break
            identities[part] = (info.st_dev, info.st_ino)
    for root in roots:
        if root in identities:
            for other in roots:
                if root != other:
                    require(
                        all(identities[root] != identities.get(part) for part in (other, *other.parents)),
                        "Storage and updater state directories overlap",
                    )


def _trusted(path: Path, *, private: bool = False, executable: bool = False, owner_uid: int | None = None) -> None:
    """Reject replaceable parents, symlinks (including ancestors) and shared recovery roots."""
    require(_absolute(path), _INVALID)
    for part in (*reversed(path.parents), path):
        info = _entry(part, directory=not (executable and part == path))
        if os.name == "posix":
            require(_owner_matches(info.st_uid, os.geteuid(), owner_uid if part == path else None), _INVALID)
            sticky_parent = part != path and info.st_uid == 0 and info.st_mode & stat.S_ISVTX
            require(sticky_parent or not info.st_mode & 0o022, _INVALID)
            if private and part == path:
                require(info.st_uid == os.geteuid() and not info.st_mode & 0o077, _INVALID)
    if executable:
        require(os.access(path, os.X_OK), "Backup hook is not executable")


def sync_directory(path: Path) -> None:
    if os.name == "posix":
        fd = os.open(path, os.O_RDONLY | os.O_DIRECTORY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def _mounts() -> set[Path]:
    # Path.is_mount alone misses Linux bind mounts on the same filesystem.
    if sys.platform != "linux":
        return set()
    points = set()
    for line in Path("/proc/self/mountinfo").read_bytes().splitlines():
        name = re.sub(rb"\\([0-7]{3})", lambda m: bytes([int(m[1], 8)]), line.split()[4])
        points.add(Path(os.fsdecode(name)))
    return points


def require_unmounted(root: Path) -> None:
    """Do not let retention cross a volume boundary, even on the same device."""
    require(root.resolve() == root and not root.is_mount(), _INVALID)
    require(not any(mount.is_relative_to(root) for mount in _mounts()), _INVALID)


def _tree(root: Path, *, storage: bool = False, owner_uid: int | None = None) -> Iterator[tuple[Path, os.stat_result]]:
    device = _entry(root, directory=True).st_dev
    mounts = _mounts()

    def visit(path: Path) -> Iterator[tuple[Path, os.stat_result]]:
        info = _entry(path)
        require(info.st_dev == device and not info.st_mode & (stat.S_ISUID | stat.S_ISGID), _INVALID)
        if storage:
            require(path.parent != root or not path.name.startswith(_STAGE), "Interrupted restore needs inspection")
            if os.name == "posix":
                require(_owner_matches(info.st_uid, os.geteuid(), owner_uid) and not info.st_mode & 0o022, _INVALID)
        if path != root or not storage:
            require(path not in mounts and not (stat.S_ISDIR(info.st_mode) and path.is_mount()), _INVALID)
        if stat.S_ISDIR(info.st_mode):
            for child in sorted(path.iterdir()):
                yield from visit(child)
        yield path, info

    return visit(root)


def tree_digest(root: Path, *, sync: bool = False, allow_empty: bool = False) -> str:
    """Commit to file contents, names, empty directories, ownership and modes without trusting stored paths."""
    digest = hashlib.sha256()
    files = 0
    for path, info in _tree(root):
        digest.update(os.fsencode(path.relative_to(root)) + b"\0")
        digest.update(f"{info.st_mode}:{info.st_uid}:{info.st_gid}\0".encode("ascii"))
        if stat.S_ISREG(info.st_mode):
            files += 1
            with path.open("rb") as stream:
                require(os.path.samestat(info, os.fstat(stream.fileno())), _INVALID)
                digest.update(hashlib.file_digest(stream, "sha256").digest())
                if sync and os.name == "posix":
                    os.fsync(stream.fileno())
        elif sync:
            sync_directory(path)
    require(files or allow_empty, "The backup is empty")
    return digest.hexdigest()


def _copy(root: Path, target: Path, owner_uid: int | None) -> None:
    # Post-order traversal applies restrictive permissions only after the children are written.
    target.mkdir(mode=0o700)
    for path, info in _tree(root, storage=True, owner_uid=owner_uid):
        dest = target / path.relative_to(root)
        if stat.S_ISDIR(info.st_mode):
            dest.mkdir(mode=0o700, parents=True, exist_ok=True)
        else:
            dest.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            with path.open("rb") as source, dest.open("xb") as output:
                require(os.path.samestat(info, os.fstat(source.fileno())), _INVALID)
                shutil.copyfileobj(source, output)
                if os.name == "nt":
                    output.flush()
                    os.fsync(output.fileno())
            current = path.lstat()
            require(os.path.samestat(info, current) and current.st_ctime_ns == info.st_ctime_ns, _INVALID)
        if os.name == "posix" and (info.st_uid, info.st_gid) != (os.geteuid(), os.getegid()):
            os.chown(dest, info.st_uid, info.st_gid)
        # Never copy file capabilities, ACLs or other privileged extended attributes.
        dest.chmod(stat.S_IMODE(info.st_mode))
        os.utime(dest, ns=(info.st_atime_ns, info.st_mtime_ns))


def _hook(argv: tuple[str, ...], payload: Path, timeout: int) -> None:
    # Hooks are installed by the operator. Do not inherit tokens, shell settings or database credentials.
    _trusted(Path(argv[0]), executable=True)
    try:
        status = run_hook([*argv, str(payload)], env={"PATH": os.defpath}, cwd=payload.anchor, timeout=timeout)
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Storage hook failed or timed out") from None
    require(status == 0, "Storage hook failed")


def _check_sqlite(database: Path, key_file: Path, *, consolidate: bool) -> None:
    _entry(database, directory=False)
    require(_entry(key_file, directory=False).st_size <= 1024, _INVALID)
    key = key_file.read_bytes()
    cipher = Fernet(key)
    # Operate on the offline copy only. Recover a hot journal or checkpoint copied WAL frames.
    suffix = "?mode=rw" if consolidate else "?mode=ro&immutable=1"
    with closing(sqlite3.connect(database.as_uri() + suffix, uri=True)) as db:
        db.execute("PRAGMA trusted_schema=OFF")
        if consolidate:
            require(db.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",), _INVALID)
        require(db.execute("PRAGMA integrity_check").fetchone() == ("ok",), _INVALID)
        require(db.execute("PRAGMA foreign_key_check").fetchone() is None, _INVALID)
        pending = db.execute(
            "SELECT 1 FROM api_key_usage_reservations "
            "WHERE status IS NULL OR status NOT IN ('finalized', 'failed', 'released') LIMIT 1"
        ).fetchone()
        require(pending is None, "Outstanding usage reservations prevent the backup")
        fingerprint = db.execute(
            "SELECT value FROM runtime_sentinels WHERE name = 'encryption_key_fingerprint'"
        ).fetchone()
        require(fingerprint == ("sha256:" + hashlib.sha256(key).hexdigest(),), "Backup encryption key mismatch")
        token = db.execute("SELECT access_token_encrypted FROM accounts LIMIT 1").fetchone()
        if token:
            require(isinstance(token[0], bytes), _INVALID)
            cipher.decrypt(token[0])
    for ext in _SIDECARS:
        require(not os.path.lexists(database.with_name(database.name + ext)), _INVALID)


class Backups:
    def __init__(self, config: BackupConfig) -> None:
        self.config = config
        self._roots = {
            name: root for name, root in (("data", config.data_dir), ("config", config.config_dir)) if root is not None
        }
        raw = config.model_dump_json(exclude={"timeout_seconds"}).encode()
        self._binding = hashlib.sha256(raw).hexdigest()

    def check_state_dir(self, state_dir: Path) -> None:
        require(_absolute(state_dir), _INVALID)
        for root in self._roots.values():
            require(_disjoint(root, state_dir), "Storage and updater state directories overlap")
        if self._roots:
            with _checked():
                _distinct_roots((*self._roots.values(), state_dir))
        if self.config.mode == "hooks":
            for argv in (self.config.save_argv, self.config.validate_argv, self.config.restore_argv):
                require(_disjoint(Path(argv[0]), state_dir), _INVALID)
                _trusted(Path(argv[0]), executable=True)

    def _directory(self, directory: Path) -> None:
        self.check_state_dir(directory)
        _trusted(directory, private=True)

    def _storage(self, name: str, root: Path) -> int | None:
        uid = self.config.data_owner_uid if name == "data" else None
        require(uid is None or os.name == "posix", "Storage UIDs require a POSIX host")
        _trusted(root, owner_uid=uid)
        return uid

    def _manifest(self, directory: Path) -> str:
        self._directory(directory)
        marker = directory / _MANIFEST
        require(_entry(marker, directory=False).st_size == 129, _INVALID)
        binding, digest = marker.read_text(encoding="ascii").split(" ")
        require(binding == self._binding and re.fullmatch("[0-9a-f]{64}", digest), _INVALID)
        payload = directory / _PAYLOAD
        _trusted(payload, private=True)
        if self._roots:
            for name in self._roots:
                _entry(payload / name, directory=True)
            for name in (self.config.database_name, self.config.key_name):
                _entry(payload / "data" / name, directory=False)
        else:
            require(next(payload.iterdir(), None), _INVALID)
        return digest

    def available(self, directory: Path) -> bool:
        """Quick presence and configuration check. Never launch hooks or read the database here."""
        try:
            with _checked():
                self._manifest(directory)
        except RuntimeError:
            return False
        return True

    def _sqlite(self, payload: Path, *, consolidate: bool) -> None:
        root = payload / "data"
        _check_sqlite(root / self.config.database_name, root / self.config.key_name, consolidate=consolidate)

    def save(self, directory: Path) -> None:
        with _checked():
            self._directory(directory)
            require(next(directory.iterdir(), None) is None, "Backup directory must be empty")
            payload = directory / _PAYLOAD
            payload.mkdir(mode=0o700)
            if self.config.mode == "sqlite":
                for name, root in self._roots.items():
                    _copy(root, payload / name, self._storage(name, root))
                self._sqlite(payload, consolidate=True)
            else:
                _hook(self.config.save_argv, payload, self.config.timeout_seconds)
                _trusted(payload, private=True)
            digest = tree_digest(payload, sync=True)
            if self.config.mode == "hooks":
                self._validate_hook(payload, digest)
            # Only publish a completion marker after validation and durable writes.
            with (directory / _MANIFEST).open("xb") as marker:
                marker.write(f"{self._binding} {digest}".encode("ascii"))
                marker.flush()
                os.fsync(marker.fileno())
            sync_directory(directory)

    def _validate_hook(self, payload: Path, digest: str) -> None:
        _hook(self.config.validate_argv, payload, self.config.timeout_seconds)
        _trusted(payload, private=True)
        require(tree_digest(payload) == digest, "Validation modified the backup")

    def checksum(self, directory: Path) -> str:
        """Verify the stored files without running an external hook on a live deployment."""
        with _checked():
            digest = self._manifest(directory)
            require(tree_digest(directory / _PAYLOAD) == digest, "Backup checksum mismatch")
            return digest

    def validate(self, directory: Path) -> None:
        with _checked():
            digest = self.checksum(directory)
            payload = directory / _PAYLOAD
            if self.config.mode == "hooks":
                self._validate_hook(payload, digest)
            else:
                self._sqlite(payload, consolidate=False)

    def restore(self, directory: Path) -> None:
        self.validate(directory)
        payload = directory / _PAYLOAD
        with _checked():
            if self.config.mode == "hooks":
                _hook(self.config.restore_argv, payload, self.config.timeout_seconds)
            else:
                self._replace(payload)

    def _replace(self, payload: Path) -> None:
        # Preserve the root inode for Docker bind mounts and local named volumes. Never
        # open the current database, which a failed migration may have left unreadable.
        stages: dict[Path, Path] = {}
        moves: list[tuple[Path, Path]] = []
        try:
            for name, root in self._roots.items():
                owner_uid = self._storage(name, root)
                for _ in _tree(root, storage=True, owner_uid=owner_uid):
                    pass
                stage = Path(tempfile.mkdtemp(prefix=_STAGE, dir=root))
                stages[root] = stage
                (stage / "old").mkdir(mode=0o700)
                _copy(payload / name, stage / "new", owner_uid)
                expected = tree_digest(payload / name, allow_empty=True)
                require(tree_digest(stage / "new", sync=True, allow_empty=True) == expected, _INVALID)
                sync_directory(stage)
            for root, stage in stages.items():
                for source, target in ((root, stage / "old"), (stage / "new", root)):
                    for item in sorted(source.iterdir()):
                        if item == stage:
                            continue
                        dest = target / item.name
                        require(not os.path.lexists(dest), _INVALID)
                        item.rename(dest)
                        moves.append((item, dest))
                    sync_directory(target)
                    sync_directory(source)
        except BaseException:
            # A second failure keeps the staged files for manual recovery.
            for source, target in reversed(moves):
                require(not os.path.lexists(source), _INVALID)
                target.rename(source)
            for root, stage in stages.items():
                shutil.rmtree(stage)
                sync_directory(root)
            raise
        for root, stage in stages.items():
            shutil.rmtree(stage)
            sync_directory(root)
