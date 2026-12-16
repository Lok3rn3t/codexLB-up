"""Switch a fixed systemd service between immutable, in-place Python environments."""

from __future__ import annotations

import hashlib
import os
import re
import shutil
import stat
import subprocess
import sys
import tempfile
import uuid
from email.parser import BytesHeaderParser
from pathlib import Path
from typing import Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.updater.backups import require_unmounted, sync_directory
from app.updater.releases import canonical_version, checked_hash

_INDEX = "https://pypi.org/simple"
_POINT = "python.json"
_MARK = ".codex-lb-updater"
_UID = r"[a-f0-9]{32}"
_BIN = "Scripts" if os.name == "nt" else "bin"
_PYTHON = "python.exe" if os.name == "nt" else "python"
_APP = "codex-lb.exe" if os.name == "nt" else "codex-lb"


class PythonConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    driver: Literal["python", "uv"]
    root: Path
    python: Path
    uv: Path | None = None
    unit: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.@-]{0,126}\.service$")
    extras: tuple[Literal["metrics", "tracing"], ...] = ()

    @model_validator(mode="after")
    def _paths(self) -> Self:
        if (self.driver == "uv") != (self.uv is not None):
            raise ValueError("Only the uv driver requires a uv executable")
        if not self.root.is_absolute() or self.root.parent == self.root or ".." in self.root.parts:
            raise ValueError("Use a dedicated absolute Python deployment root")
        for path in (self.python, self.uv):
            if path and (not path.is_absolute() or ".." in path.parts or path.is_relative_to(self.root)):
                raise ValueError("Use absolute tool paths outside the deployment root")
        if len(set(self.extras)) != len(self.extras):
            raise ValueError("Duplicate Python extras")
        return self


class _Point(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, hide_input_in_errors=True)
    owner: str = Field(pattern=r"^[a-f0-9]{64}$")
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_.-]{0,100}$")
    version: str
    fingerprint: str = Field(pattern=r"^[a-f0-9]{64}$")
    size: int = Field(ge=0)
    lease: str | None = Field(default=None, pattern=f"^{_UID}$")


def _require(condition: object) -> None:
    if not condition:
        raise RuntimeError("Python deployment, service or recovery material does not match")


def _trusted(path: Path) -> None:
    _require(path.resolve(strict=True) == path.absolute() and not path.is_junction())
    if os.name == "posix":
        info = path.stat()
        _require(info.st_uid == os.geteuid() and not info.st_mode & 0o022)


def _write(path: Path, data: bytes) -> None:
    with os.fdopen(os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600), "wb") as stream:
        stream.write(data)
        stream.flush()
        os.fsync(stream.fileno())
    sync_directory(path.parent)


def _private_bytes(path: Path) -> bytes:
    _trusted(path)
    info = path.lstat()
    _require(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 4096)
    if os.name == "posix":
        _require(not info.st_mode & 0o077)
    return path.read_bytes()


def _seal_uv_lock(env: Path) -> None:
    """uv deliberately overrides umask for its empty, shared lock file."""
    if os.name != "posix":
        return
    try:
        fd = os.open(env / ".lock", os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    except FileNotFoundError:
        return
    try:
        info = os.fstat(fd)
        _require(
            stat.S_ISREG(info.st_mode) and info.st_uid == os.geteuid() and info.st_nlink == 1 and info.st_size == 0
        )
        os.fchmod(fd, 0o600)
        os.fsync(fd)
    finally:
        os.close(fd)


def _version(env: Path) -> str:
    _trusted(env)
    require_unmounted(env)
    _require((env / "pyvenv.cfg").is_file())
    for executable in (env / _BIN / _PYTHON, env / _BIN / _APP):
        _require(executable.is_file() and os.access(executable, os.X_OK))
    base = "Lib" if os.name == "nt" else "lib/python*"
    metadata = list(env.glob(f"{base}/site-packages/codexlb_up-*.dist-info/METADATA"))
    _require(len(metadata) == 1)
    _trusted(metadata[0])
    with metadata[0].open("rb") as stream:
        fields = BytesHeaderParser().parsebytes(stream.read(1024 * 1024))
    _require(fields.get_all("Name") == ["codexLB-up"] and len(fields.get_all("Version", [])) == 1)
    return canonical_version(fields["Version"])


def _inventory(env: Path, *, sync: bool = False) -> tuple[str, int]:
    """Cover the installed files without following Python or package symlinks."""

    def on_error(error: OSError) -> None:
        raise error

    h = hashlib.sha256()
    size = 0
    directories: list[Path] = []
    require_unmounted(env)
    for base, dirs, files in env.walk(on_error=on_error):
        if os.name == "posix":
            info = base.stat()
            _require(info.st_uid == os.geteuid() and not info.st_mode & 0o022)
            if sync:
                directories.append(base)
        dirs[:] = sorted(n for n in dirs if n != "__pycache__" and not (base == env and n == _MARK))
        for name in sorted(files):
            path = base / name
            info = path.lstat()
            h.update(os.fsencode(str(path.relative_to(env))) + b"\x00")
            if stat.S_ISLNK(info.st_mode):
                h.update(b"link:" + os.fsencode(os.readlink(path)) + b"\x00")
            else:
                _require(stat.S_ISREG(info.st_mode))
                if os.name == "posix":
                    _require(info.st_uid == os.geteuid() and not info.st_mode & 0o022)
                    h.update(stat.S_IMODE(info.st_mode).to_bytes(2, "little"))
                with path.open("rb") as stream:
                    _require(os.path.samestat(info, os.fstat(stream.fileno())))
                    h.update(hashlib.file_digest(stream, "sha256").digest())
                    if sync and os.name == "posix":
                        os.fsync(stream.fileno())
                size += info.st_size
    for directory in reversed(directories):
        sync_directory(directory)
    return h.hexdigest(), size


def _command(args: list[str], temp: Path, *, timeout: int = 600) -> bytes:
    # Do not inherit pip/uv configuration, proxies, Python search paths, or credentials.
    env = dict(
        PATH=os.defpath,
        HOME=str(temp),
        USERPROFILE=str(temp),
        TMPDIR=str(temp),
        TMP=str(temp),
        TEMP=str(temp),
        LOCALAPPDATA=str(temp),
        APPDATA=str(temp),
        XDG_CONFIG_HOME=str(temp),
        XDG_CACHE_HOME=str(temp),
        PIP_CONFIG_FILE=os.devnull,
        PYTHONNOUSERSITE="1",
    )
    try:
        return subprocess.run(
            args,
            cwd=temp,
            env=env,
            check=True,
            timeout=timeout,
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            umask=0o022 if os.name == "posix" else -1,
        ).stdout
    except (OSError, subprocess.SubprocessError):
        raise RuntimeError("Isolated package or service operation failed") from None


class PythonDriver:
    def __init__(self, config: PythonConfig) -> None:
        self.config = config
        self._versions = config.root / "versions"
        self._link = config.root / "current"
        self._owner = hashlib.sha256(config.model_dump_json().encode()).hexdigest()

    def _current(self) -> Path:
        _trusted(self.config.root)
        _trusted(self._versions)
        _require(self._link.is_symlink())
        current = self._link.resolve(strict=True)
        _require(current.parent == self._versions)
        _trusted(current)
        return current

    def _install(self, env: Path, wheel: Path, digest: str) -> None:
        extras = "[" + ",".join(self.config.extras) + "]" if self.config.extras else ""
        package = f"codexLB-up{extras} @ {wheel.as_uri()}#sha256={digest}"
        exe = str(env / _BIN / _PYTHON)
        base = str(self.config.python)
        with tempfile.TemporaryDirectory(dir=wheel.parent) as scratch:
            temp = Path(scratch)
            if self.config.uv:
                uv = [str(self.config.uv), "--no-config", "--no-cache", "--no-python-downloads", "--no-progress"]
                _command([*uv, "venv", "--no-project", "--python", base, str(env)], temp)
                _command(
                    [
                        *uv,
                        "pip",
                        "install",
                        "--python",
                        exe,
                        "--default-index",
                        _INDEX,
                        "--no-sources",
                        "--only-binary",
                        ":all:",
                        "--link-mode",
                        "copy",
                        package,
                    ],
                    temp,
                )
                _command([*uv, "pip", "check", "--python", exe], temp)
            else:
                _command([base, "-I", "-B", "-m", "venv", str(env)], temp)
                pip = [
                    exe,
                    "-I",
                    "-B",
                    "-m",
                    "pip",
                    "--isolated",
                    "--disable-pip-version-check",
                    "--no-input",
                    "--no-cache-dir",
                    "--require-virtualenv",
                ]
                # These tracing integrations publish only prereleases. Enable those names
                # explicitly for pip 25 while retaining the wheel's minimum versions.
                requirements = [package]
                if "tracing" in self.config.extras:
                    requirements.extend(
                        f"opentelemetry-instrumentation-{lib}>=0b0"
                        for lib in ("aiohttp-client", "fastapi", "sqlalchemy")
                    )
                _command([*pip, "install", "--index-url", _INDEX, "--only-binary=:all:", *requirements], temp)
                _command([*pip, "check"], temp)

    def _record(self, directory: Path, env: Path, *, created: bool = False) -> None:
        _trusted(directory)
        require_unmounted(directory)
        version = _version(env)
        mark = env / _MARK
        checksum, size = _inventory(env, sync=created)
        if created:
            mark.mkdir(mode=0o700)
            sync_directory(env)
            sync_directory(self._versions)
        managed = mark.exists()
        point = _Point(
            owner=self._owner,
            name=env.name,
            version=version,
            fingerprint=checksum,
            size=size,
            lease=uuid.uuid4().hex if managed else None,
        )
        if managed:
            _trusted(mark)
            _require(re.fullmatch("lb-" + _UID, env.name))
            identity = point.model_dump_json(exclude={"lease"}).encode()
            if created:
                _write(mark / "owner", identity)
            else:
                _require(_private_bytes(mark / "owner") == identity)
        raw = point.model_dump_json().encode()
        _write(directory / _POINT, raw)
        sync_directory(directory.parent)
        if point.lease:
            _write(mark / point.lease, hashlib.sha256(raw).digest())

    def stage(self, version: str, artifact: str, directory: Path) -> None:
        version = canonical_version(version)
        expected = f"codexlb_up-{version.replace('-beta.', 'b')}-py3-none-any.whl"
        _require(artifact == expected)
        wheel = directory.absolute() / expected
        require_unmounted(directory)
        _trusted(wheel)
        _require(wheel.is_file() and 0 < wheel.stat().st_size <= 32 * 1024**2)
        # prepare() verified the public release bytes. Pin the direct local requirement
        # to those bytes so neither resolver can select a different application wheel.
        receipt = wheel.parent / "SHA256SUMS.txt"
        _trusted(receipt)
        _require(receipt.is_file() and receipt.stat().st_size <= 16384)
        digest = checked_hash(receipt.read_bytes(), expected, wheel.read_bytes())
        self._current()
        env = self._versions / ("lb-" + uuid.uuid4().hex)
        env.mkdir(mode=0o700)
        identity = env.lstat()
        try:
            require_unmounted(env)
            self._install(env, wheel, digest)
            _require(os.path.samestat(env.lstat(), identity))
            require_unmounted(env)
            if self.config.driver == "uv":
                _seal_uv_lock(env)
            if os.name == "posix":
                env.chmod(0o755)  # The operator's own umask may be 077.
            _require(_version(env) == version)
            self._record(directory, env, created=True)
        except BaseException:
            # Only this call's exclusive, unpublished directory can be removed here.
            if env.exists():
                self._remove(env, identity)
            raise

    def capture(self, directory: Path) -> None:
        self._unit()
        current = self._current()
        _require(self._running(current))
        self._record(directory, current)

    def _load(self, directory: Path) -> tuple[_Point, Path]:
        require_unmounted(directory)
        raw = _private_bytes(directory / _POINT)
        point = _Point.model_validate_json(raw)
        _require(point.owner == self._owner)
        env = self._versions / point.name
        _require(_version(env) == point.version)
        mark = env / _MARK
        if point.lease:
            _trusted(mark)
            _require(
                re.fullmatch("lb-" + _UID, env.name)
                and _private_bytes(mark / "owner") == point.model_dump_json(exclude={"lease"}).encode()
                and _private_bytes(mark / point.lease) == hashlib.sha256(raw).digest()
            )
        else:
            _require(not mark.exists())
        return point, env

    def captured_version(self, directory: Path) -> str:
        point, _ = self._load(directory)
        return point.version

    def available(self, directory: Path) -> bool:
        try:
            self._load(directory)
        except (OSError, RuntimeError, ValueError):
            return False
        return True

    def _ready(self, directory: Path) -> Path:
        point, env = self._load(directory)
        _require(_inventory(env) == (point.fingerprint, point.size))
        return env

    def ensure_available(self, directory: Path) -> None:
        self._ready(directory)

    def _systemctl(self, *args: str) -> bytes:
        if sys.platform != "linux":
            raise RuntimeError("A Linux systemd service is required")
        with tempfile.TemporaryDirectory() as scratch:
            return _command(
                ["/usr/bin/systemctl", "--system", "--no-ask-password", "--no-pager", *args, self.config.unit],
                Path(scratch),
                timeout=180,
            ).strip()

    def _unit(self) -> None:
        start = self._systemctl("show", "--property=ExecStart", "--value")
        commands = re.findall(rb"\{\s*path=([^;]+?)\s*;", start)
        _require(commands == [os.fsencode(self._link / "bin" / "codex-lb")])
        _require(self._systemctl("show", "--property=KillMode", "--value") in (b"control-group", b"mixed"))

    def _inactive(self) -> None:
        _require(self._systemctl("show", "--property=ActiveState", "--value") in (b"inactive", b"failed"))
        _require(self._systemctl("show", "--property=MainPID", "--value") == b"0")
        _require(self._systemctl("show", "--property=ControlPID", "--value") == b"0")

    def _running(self, current: Path) -> bool:
        pid = self._systemctl("show", "--property=MainPID", "--value")
        if pid == b"0":
            self._inactive()
            return False
        _require(re.fullmatch(rb"[1-9][0-9]*", pid))
        # A virtualenv's interpreter often symlinks to a shared system Python.
        # Compare the original argv[0] with the permanent path in the shebang.
        proc = Path("/proc") / pid.decode("ascii")
        args = (proc / "cmdline").read_bytes().split(b"\0", 2)
        _require(len(args) == 3)
        executable = Path(os.fsdecode(args[0]))
        script = Path(os.fsdecode(args[1]))
        _require(
            executable.parent == current / "bin"
            and re.fullmatch(r"python(?:3(?:\.[0-9]+)?)?", executable.name)
            and script in (self._link / "bin/codex-lb", current / "bin/codex-lb")
            and (proc / "exe").samefile(executable)
            and self._systemctl("show", "--property=MainPID", "--value") == pid
            and self._current() == current
        )
        return True

    def stop(self) -> None:
        self._unit()
        self._running(self._current())
        self._systemctl("stop")
        self._inactive()

    def activate(self, directory: Path) -> None:
        target = self._ready(directory)
        self._unit()
        self._inactive()
        previous = self._current()
        fresh = self.config.root / (".next-" + uuid.uuid4().hex)
        fresh.symlink_to(target, target_is_directory=True)
        try:
            _require(self._current() == previous)
            os.replace(fresh, self._link)
            sync_directory(self.config.root)
        finally:
            fresh.unlink(missing_ok=True)
        self._systemctl("start")

    def _remove(self, env: Path, identity: os.stat_result) -> None:
        # Recheck the service and mount table for both failed installations and retention.
        _require(env.parent == self._versions and re.fullmatch("lb-" + _UID, env.name))
        self._unit()
        current = self._current()
        self._running(current)
        _trusted(env)
        require_unmounted(env)
        _require(current != env and self._current() == current and os.path.samestat(identity, env.lstat()))
        shutil.rmtree(env)
        sync_directory(self._versions)

    def discard(self, directory: Path) -> None:
        path = directory / _POINT
        if not path.exists():
            return
        require_unmounted(directory)
        point = _Point.model_validate_json(_private_bytes(path))
        _require(point.owner == self._owner)
        if not point.lease:
            return  # The bootstrap environment belongs to the operator.
        env = self._versions / point.name
        mark = env / _MARK
        lease = mark / point.lease
        if not lease.exists():
            return
        identity = env.lstat()
        checked, target = self._load(directory)
        _require(checked == point and target == env)
        if self._current() == env or any(item.name not in (point.lease, "owner") for item in mark.iterdir()):
            require_unmounted(env)
            lease.unlink()
            sync_directory(mark)
            return
        # Preserve an environment if someone has added files or modified its contents.
        _require(_inventory(env) == (point.fingerprint, point.size))
        self._remove(env, identity)

    def storage(self) -> int:
        _trusted(self._versions)
        total = 0
        for folder in self._versions.glob("lb-*"):
            marker = folder / _MARK / "owner"
            if marker.is_file() and marker.resolve() == marker:
                point = _Point.model_validate_json(_private_bytes(marker))
                if point.owner == self._owner and point.name == folder.name:
                    total += point.size
        return total
