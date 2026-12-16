from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app.updater import backups
from app.updater import python_driver as driver
from app.updater.python_driver import PythonConfig, PythonDriver

pytestmark = pytest.mark.unit
WHEEL = "codexlb_up-1.2.3b2-py3-none-any.whl"
DIGEST = hashlib.sha256(b"checked").hexdigest()


def _populate(path: Path, version: str) -> None:
    bin_dir = path / driver._BIN
    bin_dir.mkdir(parents=True)
    for file in (driver._PYTHON, driver._APP):
        (bin_dir / file).write_bytes(b"executable")
        (bin_dir / file).chmod(0o755)
    (path / "pyvenv.cfg").write_text("include-system-site-packages = false\n")
    lib = "Lib" if os.name == "nt" else "lib/python3.13"
    dist = path / lib / "site-packages" / f"codexlb_up-{version}.dist-info"
    dist.mkdir(parents=True)
    (dist / "METADATA").write_text(f"Name: codexLB-up\nVersion: {version}\n")
    (dist.parent / "dependency").write_text("original")


def _links(root: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    if os.name != "nt":
        return
    # Windows runners can lack symlink privileges. Emulate just the deployment pointer.
    resolve, is_link = Path.resolve, Path.is_symlink

    def selected(path: Path) -> bool:
        return path.parent == root and (path.name == "current" or path.name.startswith(".next-"))

    def target(path: Path, strict: bool = False) -> Path:
        return Path(path.read_text()) if selected(path) and path.is_file() else resolve(path, strict=strict)

    def point(path: Path, dest: Path, target_is_directory: bool) -> None:
        assert selected(path) and target_is_directory
        path.write_text(str(dest))

    monkeypatch.setattr(Path, "resolve", target)
    monkeypatch.setattr(Path, "is_symlink", lambda path: path.is_file() if selected(path) else is_link(path))
    monkeypatch.setattr(Path, "symlink_to", point)


class Service:
    def __init__(self, root: Path) -> None:
        self.path = root / "current" / "bin" / "codex-lb"
        self.status = b"active"
        self.kill_mode = b"control-group"
        self.pid: bytes | None = None
        self.control_pid = b"0"
        self.interpreter: Path | None = None
        self.matches = True
        self.script: Path | None = None
        self.fail = False
        self.commands: list[list[str]] = []

    def control(self, *args: str) -> bytes:
        match args:
            case "show", "--property=ExecStart", "--value":
                return b"{ path=" + os.fsencode(self.path) + b" ; argv[]=hidden ; }"
            case "show", "--property=ActiveState", "--value":
                return self.status
            case "show", "--property=KillMode", "--value":
                return self.kill_mode
            case "show", "--property=MainPID", "--value":
                return self.pid or (b"1234" if self.status == b"active" else b"0")
            case "show", "--property=ControlPID", "--value":
                return self.control_pid
            case ("stop",):
                self.status = b"inactive"
            case ("start",):
                if self.fail:
                    self.status = b"failed"
                    raise RuntimeError("service refused to start")
                self.status = b"active"
            case _:
                pytest.fail("Unexpected systemd command")
        return b""

    def installer(self, args: list[str], temp: Path) -> bytes:
        assert temp.is_dir()
        self.commands.append(args)
        if "venv" in args:
            _populate(Path(args[-1]), "1.2.3b2")
        elif "check" in args and self.fail:
            raise RuntimeError("missing dependency")
        return b""


def _setup(tmp_path: Path, monkeypatch: pytest.MonkeyPatch, kind: str = "python") -> tuple[PythonDriver, Service, Path]:
    root = tmp_path / "deploy"
    _links(root, monkeypatch)
    original = root / "versions" / "bootstrap"
    _populate(original, "1.2.2")
    (root / "current").symlink_to(original, target_is_directory=True)
    config = PythonConfig.model_validate(
        {
            "root": root,
            "driver": kind,
            "python": tmp_path / "python",
            "uv": tmp_path / "uv" if kind == "uv" else None,
            "unit": "example.service",
            "extras": ["metrics", "tracing"],
        }
    )
    instance = PythonDriver(config)
    service = Service(root)
    read_bytes = Path.read_bytes
    samefile = Path.samefile

    def read(path: Path) -> bytes:
        if path == Path("/proc/1234/cmdline"):
            exe = service.interpreter or (root / "current").resolve() / "bin/python"
            return os.fsencode(exe) + b"\0" + os.fsencode(service.script or service.path) + b"\0"
        return read_bytes(path)

    def matches(path: Path, other: Path) -> bool:
        if path == Path("/proc/1234/exe"):
            return service.matches
        return samefile(path, other)

    monkeypatch.setattr(Path, "read_bytes", read)
    monkeypatch.setattr(Path, "samefile", matches)
    monkeypatch.setattr(instance, "_systemctl", service.control)
    monkeypatch.setattr(driver, "_command", service.installer)
    dest = tmp_path / "candidate"
    dest.mkdir(mode=0o700)
    (dest / WHEEL).write_bytes(b"checked")
    (dest / "SHA256SUMS.txt").write_text(f"{DIGEST}  {WHEEL}\n")
    return instance, service, dest


@pytest.mark.parametrize("kind", ["python", "uv"])
def test_fixed_resolvers_and_reusable_recovery(kind: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    updater, service, candidate = _setup(tmp_path, monkeypatch, kind)
    root = updater.config.root
    before, first, second = [tmp_path / n for n in ("before", "first", "second")]
    for path in (before, first, second):
        path.mkdir(mode=0o700)
    updater.stage("1.2.3-beta.2", WHEEL, candidate)
    create, install, check = service.commands
    assert "venv" in create and "check" in check and "https://pypi.org/simple" in install
    assert "--pre" not in install and any(arg.endswith("#sha256=" + DIGEST) for arg in install)
    if kind == "uv":
        assert {"--no-config", "--no-sources", "--only-binary", "--no-python-downloads"} <= set(install)
    else:
        assert {"--isolated", "--only-binary=:all:", "--require-virtualenv"} <= set(install)
        assert "opentelemetry-instrumentation-aiohttp-client>=0b0" in install
    updater.capture(before)
    assert updater.captured_version(before) == "1.2.2"
    assert updater.captured_version(candidate) == "1.2.3-beta.2"
    assert updater.available(before) and updater.available(candidate)
    updater.ensure_available(candidate)
    size = updater.storage()
    assert size > 0
    with pytest.raises(RuntimeError):
        updater.activate(candidate)
    updater.stop()
    updater.activate(candidate)
    managed = (root / "current").resolve()
    updater.capture(first)
    updater.capture(second)
    updater.discard(candidate)
    assert updater.storage() == size and managed.is_dir()
    for point in (before, first, before, second, before):
        updater.stop()
        updater.activate(point)
        assert service.status == b"active"
    updater.discard(first)
    assert managed.is_dir() and updater.available(second)
    updater.discard(second)
    updater.discard(second)
    assert not managed.exists() and updater.storage() == 0
    updater.discard(before)
    assert (root / "versions" / "bootstrap").is_dir()


def test_failed_start_can_restore_without_relocating_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    updater, service, candidate = _setup(tmp_path, monkeypatch)
    original = tmp_path / "previous"
    original.mkdir(mode=0o700)
    updater.capture(original)
    updater.stage("1.2.3b2", WHEEL, candidate)
    updater.stop()
    service.fail = True
    with pytest.raises(RuntimeError):
        updater.activate(candidate)
    service.fail = False
    updater.stop()
    updater.activate(original)
    assert (updater.config.root / "current").resolve().name == "bootstrap"
    updater.discard(candidate)
    assert updater.storage() == 0


def test_no_install_or_delete_for_untrusted_inputs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    updater, service, candidate = _setup(tmp_path, monkeypatch)
    with pytest.raises(RuntimeError):
        updater.stage("1.2.3b2", "../" + WHEEL, candidate)
    (candidate / WHEEL).write_bytes(b"modified")
    with pytest.raises(RuntimeError):
        updater.stage("1.2.3b2", WHEEL, candidate)
    assert not service.commands
    service.path = tmp_path / "unrelated"
    with pytest.raises(RuntimeError):
        updater.stop()
    assert service.status == b"active"


def test_failed_dependency_check_removes_only_new_directory(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    updater, service, candidate = _setup(tmp_path, monkeypatch)
    service.fail = True
    with pytest.raises(RuntimeError):
        updater.stage("1.2.3b2", WHEEL, candidate)
    assert not updater.available(candidate)
    assert [p.name for p in (updater.config.root / "versions").iterdir()] == ["bootstrap"]


def test_stop_requires_a_quiescent_service(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    updater, service, _ = _setup(tmp_path, monkeypatch)
    service.kill_mode = b"process"
    with pytest.raises(RuntimeError):
        updater.stop()
    assert service.status == b"active"
    service.kill_mode = b"mixed"
    service.pid = b"1234"
    with pytest.raises(RuntimeError):
        updater.stop()
    service.pid = None
    service.control_pid = b"1234"
    with pytest.raises(RuntimeError):
        updater.stop()


def test_discard_refuses_an_ambiguous_or_still_running_interpreter(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    updater, service, candidate = _setup(tmp_path, monkeypatch)
    updater.stage("1.2.3b2", WHEEL, candidate)
    versions = updater.config.root / "versions"
    managed = next(versions.glob("lb-*"))
    before = tmp_path / "before"
    before.mkdir(mode=0o700)
    for running in (managed / "bin/python", Path("/usr/bin/python"), Path("/unrelated")):
        service.interpreter = running
        with pytest.raises(RuntimeError):
            updater.capture(before)
        assert not list(before.iterdir())
        with pytest.raises(RuntimeError):
            updater.discard(candidate)
        assert managed.exists() and updater.available(candidate)
    service.interpreter = versions / "bootstrap/bin/python3.13"
    service.matches = False
    with pytest.raises(RuntimeError):
        updater.discard(candidate)
    service.matches = True
    service.script = managed / "bin/codex-lb"
    with pytest.raises(RuntimeError):
        updater.discard(candidate)
    with pytest.raises(RuntimeError):
        updater.stop()
    assert service.status == b"active"
    service.script = None
    updater.capture(before)
    updater.discard(candidate)
    assert not managed.exists() and (versions / "bootstrap").is_dir()


def test_no_removal_across_mounts_or_after_failed_install(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    updater, service, candidate = _setup(tmp_path, monkeypatch)
    versions = updater.config.root / "versions"
    updater.stage("1.2.3b2", WHEEL, candidate)
    folder = next(versions.glob("lb-*"))
    protected = next(folder.rglob("dependency"))
    mounts = {protected.parent}
    monkeypatch.setattr(backups, "_mounts", lambda: mounts)
    assert not updater.available(candidate)
    with pytest.raises(RuntimeError):
        updater.discard(candidate)
    assert protected.read_text() == "original"
    mounts.clear()
    updater.discard(candidate)
    assert not folder.exists()

    def failed_install(env: Path, wheel: Path, digest: str) -> None:
        mount = env / "foreign"
        mount.mkdir()
        (mount / "sentinel").write_text("keep")
        mounts.add(mount)
        raise RuntimeError("installation failed")

    monkeypatch.setattr(updater, "_install", failed_install)
    with pytest.raises(RuntimeError):
        updater.stage("1.2.3b2", WHEEL, candidate)
    assert next(versions.rglob("sentinel")).read_text() == "keep"
    assert service.status == b"active"


def test_lease_and_link_changes_are_durable(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    updater, _, candidate = _setup(tmp_path, monkeypatch)
    syncs: list[Path] = []
    flush = MagicMock()
    monkeypatch.setattr(driver, "sync_directory", syncs.append)
    monkeypatch.setattr(os, "fsync", flush)
    updater.stage("1.2.3b2", WHEEL, candidate)
    versions = updater.config.root / "versions"
    created = next(versions.glob("lb-*"))
    marker = created / ".codex-lb-updater"
    assert flush.call_count >= 3
    assert syncs.count(marker) == 2
    assert {created, versions, candidate, candidate.parent} <= set(syncs)
    updater.stop()
    updater.activate(candidate)
    assert syncs[-1] == updater.config.root
    updater.discard(candidate)
    assert syncs[-1] == marker


@pytest.mark.skipif(os.name != "posix", reason="POSIX deployment permissions")
def test_strict_operator_umask_allows_service_access(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    command = driver._command
    updater, _, candidate = _setup(tmp_path, monkeypatch)

    def installer(env: Path, wheel: Path, digest: str) -> None:
        command(
            [
                sys.executable,
                "-IB",
                "-c",
                """\
from pathlib import Path
Path('pyvenv.cfg').touch()
Path('bin').mkdir()
for name in ('python', 'codex-lb'):
    (Path('bin') / name).touch(mode=0o755)
dist = Path('lib/python3.13/site-packages/codexlb_up-1.2.3b2.dist-info')
dist.mkdir(parents=True)
(dist / 'METADATA').write_text('Name: codexLB-up\\nVersion: 1.2.3b2\\n')
""",
            ],
            env,
        )

    monkeypatch.setattr(updater, "_install", installer)
    previous = os.umask(0o077)
    try:
        updater.stage("1.2.3b2", WHEEL, candidate)
    finally:
        os.umask(previous)
    folder = next((updater.config.root / "versions").glob("lb-*"))
    assert folder.stat().st_mode & 0o777 == 0o755
    assert (folder / ".codex-lb-updater").stat().st_mode & 0o777 == 0o700
    assert (candidate / "python.json").stat().st_mode & 0o777 == 0o600
    assert (folder / "bin").stat().st_mode & 0o777 == 0o755
    assert (folder / "bin/codex-lb").stat().st_mode & 0o777 == 0o755
    assert next(folder.rglob("METADATA")).stat().st_mode & 0o777 == 0o644


@pytest.mark.skipif(os.name != "posix", reason="POSIX uv lock permissions")
def test_seal_only_an_owned_empty_uv_lock(tmp_path: Path) -> None:
    driver._seal_uv_lock(tmp_path)
    lock = tmp_path / ".lock"
    lock.touch()
    lock.chmod(0o666)
    driver._seal_uv_lock(tmp_path)
    assert lock.stat().st_mode & 0o777 == 0o600
    lock.write_text("unexpected")
    with pytest.raises(RuntimeError):
        driver._seal_uv_lock(tmp_path)
    lock.unlink()
    outside = tmp_path / "other"
    outside.touch()
    outside.chmod(0o644)
    lock.hardlink_to(outside)
    with pytest.raises(RuntimeError):
        driver._seal_uv_lock(tmp_path)
    lock.unlink()
    lock.symlink_to(outside)
    with pytest.raises(OSError):
        driver._seal_uv_lock(tmp_path)
    assert outside.stat().st_mode & 0o777 == 0o644


def test_corrupt_environment_is_refused_before_activation(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    updater, service, candidate = _setup(tmp_path, monkeypatch)
    updater.stage("1.2.3b2", WHEEL, candidate)
    folder = next((updater.config.root / "versions").glob("lb-*"))
    next(folder.rglob("dependency")).write_text("tampered")
    with pytest.raises(RuntimeError):
        updater.ensure_available(candidate)
    with pytest.raises(RuntimeError):
        updater.discard(candidate)
    assert next(folder.rglob("dependency")).read_text() == "tampered"
    record = candidate / "python.json"
    info = json.loads(record.read_bytes())
    info["name"] = "../bootstrap"
    record.write_text(json.dumps(info))
    assert not updater.available(candidate)
    with pytest.raises(ValueError):
        updater.discard(candidate)
    assert service.status == b"active" and folder.is_dir()


def test_installer_isolated_from_secrets_and_index_settings(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    for key in ("PIP_EXTRA_INDEX_URL", "UV_INDEX", "GITHUB_TOKEN", "PYTHONPATH", "VIRTUAL_ENV"):
        monkeypatch.setenv(key, "must-not-leak")
    process = MagicMock(side_effect=subprocess.CalledProcessError(1, ["must-not-leak"]))
    monkeypatch.setattr(subprocess, "run", process)
    with pytest.raises(RuntimeError) as exc:
        driver._command(["fixed"], tmp_path)
    env = process.call_args.kwargs["env"]
    assert "must-not-leak" not in env.values() and "must-not-leak" not in str(exc.value)
    assert env["PIP_CONFIG_FILE"] == os.devnull and env["HOME"] == str(tmp_path)
    assert not process.call_args.kwargs.get("shell")


def test_reject_external_index_and_arbitrary_unit(tmp_path: Path) -> None:
    base = {"driver": "python", "root": tmp_path / "root", "python": tmp_path / "python", "unit": "codex.service"}
    for changes in (
        {"index": "https://example.invalid"},
        {"unit": "--all"},
        {"unit": "*.service"},
        {"driver": "uv"},
        {"python": "relative"},
        {"extras": ["untrusted"]},
    ):
        with pytest.raises(ValidationError):
            PythonConfig.model_validate({**base, **changes})
