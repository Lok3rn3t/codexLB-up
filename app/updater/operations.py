"""Operator configuration, workload controls and read-only readiness checks."""

from __future__ import annotations

import subprocess
import tempfile
import time
from pathlib import Path
from typing import Annotated, Literal, Protocol

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.updater.backups import BackupConfig, Backups
from app.updater.commands import host_environment, run_hook
from app.updater.containers import ContainerConfig, Containers
from app.updater.helm import Helm, HelmConfig
from app.updater.python_driver import PythonConfig, PythonDriver
from app.updater.releases import canonical_version


class Driver(Protocol):
    def stage(self, version: str, artifact: str, directory: Path) -> None: ...
    def capture(self, directory: Path) -> None: ...
    def captured_version(self, directory: Path) -> str: ...
    def stop(self) -> None: ...
    def activate(self, directory: Path) -> None: ...
    def available(self, directory: Path) -> bool: ...
    def ensure_available(self, directory: Path) -> None: ...
    def discard(self, directory: Path) -> None: ...


class Control(Protocol):
    def ready(self) -> str: ...
    def fence(self) -> None: ...
    def drain(self, version: str) -> None: ...
    def resume(self, version: str) -> None: ...
    def verify(self, version: str) -> None: ...
    def unfence(self) -> None: ...


class TrafficConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    gate_argv: tuple[str, ...]
    probe_argv: tuple[str, ...]
    timeout_seconds: int = Field(default=180, ge=5, le=3600)

    @field_validator("gate_argv", "probe_argv")
    @classmethod
    def fixed_command(cls, value: tuple[str, ...]) -> tuple[str, ...]:
        if (
            not value
            or not Path(value[0]).is_absolute()
            or ".." in Path(value[0]).parts
            or any(not v or "\0" in v for v in value)
        ):
            raise ValueError("An operator command must start with an absolute executable path")
        return value


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    state_dir: Path
    token_file: Path
    port: int = Field(default=9467, ge=1024, le=65535)
    deployment: Annotated[ContainerConfig | PythonConfig | HelmConfig, Field(discriminator="driver")]
    backup: BackupConfig
    traffic: TrafficConfig

    @field_validator("state_dir", "token_file")
    @classmethod
    def absolute(cls, value: Path) -> Path:
        if not value.is_absolute() or ".." in value.parts:
            raise ValueError("Use absolute paths")
        return value

    def build(self) -> tuple[Driver, Backups, Control]:
        backups = Backups(self.backup)
        backups.check_state_dir(self.state_dir)
        target = self.deployment
        driver: Driver
        if isinstance(target, ContainerConfig):
            driver = Containers(target)
        elif isinstance(target, PythonConfig):
            root = target.root.resolve()
            state = self.state_dir.resolve()
            if root.is_relative_to(state) or state.is_relative_to(root):
                raise ValueError("Keep virtual environments separate from updater state")
            backups.check_state_dir(root)
            driver = PythonDriver(target)
        else:
            if self.backup.mode != "hooks":
                raise ValueError("Helm requires external database backup hooks")
            driver = Helm(target)
        return driver, backups, Traffic(self.traffic)


class Traffic:
    def __init__(self, config: TrafficConfig) -> None:
        self.config = config

    def _invoke(self, operation: Literal["ready", "drain", "resume", "fence", "unfence"], timeout: float) -> str:
        gate = operation in ("fence", "unfence")
        argv = self.config.gate_argv if gate else self.config.probe_argv
        # No shell, no stdin and no application credentials in the environment.
        with tempfile.TemporaryFile() as output:
            try:
                if run_hook(
                    [*argv, operation], env=host_environment(), timeout=timeout, output=None if gate else output
                ):
                    raise RuntimeError("Deployment control failed")
            except subprocess.TimeoutExpired:
                raise RuntimeError("Deployment control timed out") from None
            if gate:
                return ""
            output.seek(0)
            raw = output.read(65537)
            if len(raw) > 65536:
                raise RuntimeError("Unexpected deployment probe output")
        # A multi-replica wrapper prints one line per expected replica and exits
        # unsuccessfully if any instance was unreachable or missing.
        versions = {canonical_version(line) for line in raw.decode("ascii").splitlines()}
        if len(versions) != 1:
            raise RuntimeError("Missing or mixed deployment versions")
        return versions.pop()

    def ready(self) -> str:
        return self._invoke("ready", min(15, self.config.timeout_seconds))

    def fence(self) -> None:
        self._invoke("fence", self.config.timeout_seconds)

    def drain(self, version: str) -> None:
        if self._invoke("drain", self.config.timeout_seconds) != version:
            raise RuntimeError("Workload changed before drain")

    def resume(self, version: str) -> None:
        if self._invoke("resume", self.config.timeout_seconds) != version:
            raise RuntimeError("Workload changed during recovery")

    def verify(self, version: str) -> None:
        until = time.monotonic() + self.config.timeout_seconds
        while (remaining := until - time.monotonic()) > 0:
            try:
                if self._invoke("ready", min(15, remaining)) == version:
                    return
            except (OSError, ValueError, RuntimeError, subprocess.SubprocessError):
                pass
            time.sleep(min(2, max(0, until - time.monotonic())))
        raise RuntimeError("Version and readiness verification failed")

    def unfence(self) -> None:
        self._invoke("unfence", self.config.timeout_seconds)
