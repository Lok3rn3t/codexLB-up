"""One private state root per workload, held for the entire updater process lifetime."""

from __future__ import annotations

import os
import stat
import uuid
from datetime import datetime
from pathlib import Path
from typing import BinaryIO, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.updater.protocol import DEFAULT_POLICY, Identity, Job, Policy, Version


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    id: Identity
    version: Version
    created_at: datetime
    software_bytes: int = Field(ge=0)
    backup_bytes: int = Field(ge=0)
    software_digest: str = Field(pattern=r"^[0-9a-f]{64}$")
    software: bool = True
    removing: Literal["software", "all"] | None = None


class State(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    binding: str
    current: Version
    policy: Policy = DEFAULT_POLICY
    latest: Version | None = None
    checked_at: datetime | None = None
    last_window: datetime | None = None
    attempted_version: Version | None = None
    active: Job | None = None
    selected_point: Identity | None = None
    recovery_required: bool = False
    history: list[Job] = Field(default_factory=list, max_length=50)
    records: list[Record] = Field(default_factory=list)


def _acquire(stream: BinaryIO) -> None:
    if os.name == "nt":
        import msvcrt

        msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
    else:
        import fcntl

        fcntl.flock(stream, fcntl.LOCK_EX | fcntl.LOCK_NB)


def _sync_directory(directory: Path) -> None:
    if os.name == "posix":
        fd = os.open(directory, os.O_RDONLY)
        try:
            os.fsync(fd)
        finally:
            os.close(fd)


def private_dir(root: Path) -> None:
    info = root.lstat()
    if root.resolve() != root or not stat.S_ISDIR(info.st_mode):
        raise RuntimeError("A real directory is required")
    if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise RuntimeError("The updater must own its private directory with mode 0700")


class Journal:
    def __init__(self, root: Path) -> None:
        self.root = root
        root.mkdir(mode=0o700, exist_ok=True)
        private_dir(root)
        self.path = root / "state.json"
        lock = root / "lock"
        if lock.is_symlink() or self.path.is_symlink():
            raise RuntimeError("Invalid updater state paths")
        self._lock = lock.open("a+b")
        try:
            _acquire(self._lock)
        except OSError:
            self.close()
            raise RuntimeError("Updater state is already locked") from None

    def close(self) -> None:
        self._lock.close()

    def load(self, binding: str) -> State | None:
        if not self.path.exists():
            if any(child.name != "lock" for child in self.root.iterdir()):
                raise RuntimeError("State is missing from a nonempty updater directory")
            return None
        state = State.model_validate_json(self.path.read_bytes())
        if state.binding != binding or len({item.id for item in state.records}) != len(state.records):
            raise RuntimeError("The saved state does not match this deployment")
        return state

    def save(self, state: State) -> None:
        temporary = self.root / f".state-{uuid.uuid4().hex}"
        try:
            with temporary.open("xb") as stream:
                stream.write(state.model_dump_json().encode("utf-8"))
                stream.flush()
                os.fsync(stream.fileno())
            os.replace(temporary, self.path)
            _sync_directory(self.root)
        finally:
            temporary.unlink(missing_ok=True)
