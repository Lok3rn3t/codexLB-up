"""Exercise real systemd, pip and uv on an explicitly enabled GitHub-hosted Linux VM."""

from __future__ import annotations

import base64
import hashlib
import os
import shutil
import subprocess
import sys
import tempfile
import time
import uuid
import zipfile
from collections.abc import Generator
from contextlib import contextmanager
from pathlib import Path
from typing import Literal

import pytest

from app.updater import python_driver
from app.updater.python_driver import PythonConfig, PythonDriver

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        sys.platform != "linux"
        or os.environ.get("CODEX_LB_TEST_DISPOSABLE_SYSTEMD") != "1"
        or os.environ.get("RUNNER_ENVIRONMENT") != "github-hosted",
        reason="requires an explicitly enabled disposable GitHub-hosted Linux runner",
    ),
]

_PROGRAM = """\
import sys
import time
from importlib.metadata import version
from pathlib import Path

def main():
    Path(sys.argv[1]).write_text(version("codexLB-up"))
    time.sleep(300)
"""


def _wheel(directory: Path, version: str) -> Path:
    """A local, dependency-free console script with the same distribution and entry-point names."""
    directory.mkdir(mode=0o700)
    stem = f"codexlb_up-{version}"
    meta = stem + ".dist-info"
    files = {
        "probe.py": _PROGRAM,
        f"{meta}/METADATA": f"Metadata-Version: 2.1\nName: codexLB-up\nVersion: {version}\n",
        f"{meta}/WHEEL": "Wheel-Version: 1.0\nRoot-Is-Purelib: true\nTag: py3-none-any\n",
        f"{meta}/entry_points.txt": "[console_scripts]\ncodex-lb = probe:main\n",
    }
    path = directory / f"{stem}-py3-none-any.whl"
    entries = []
    with zipfile.ZipFile(path, "x") as archive:
        for name, contents in files.items():
            data = contents.encode()
            archive.writestr(name, data)
            digest = base64.urlsafe_b64encode(hashlib.sha256(data).digest()).rstrip(b"=").decode()
            entries.append(f"{name},sha256={digest},{len(data)}\n")
        archive.writestr(f"{meta}/RECORD", "".join(entries) + f"{meta}/RECORD,,\n")
    (directory / "SHA256SUMS.txt").write_text(f"{hashlib.sha256(path.read_bytes()).hexdigest()}  {path.name}\n")
    return path


def _run(*args: str | Path) -> None:
    subprocess.run(args, check=True, timeout=60, stdin=subprocess.DEVNULL)


@contextmanager
def _service(directory: Path, unit: str, monkeypatch: pytest.MonkeyPatch) -> Generator[Path]:
    # Run the test and fixture as the unprivileged runner. Only manage our unique
    # temporary unit through sudo, without granting systemd privileges to the service.
    assert os.name == "posix" and os.geteuid() != 0
    result = directory / "version"
    source = directory / unit
    runtime = Path("/run/systemd/system") / unit
    source.write_text(
        "[Unit]\n"
        "StartLimitBurst=10\n"
        "[Service]\n"
        "Type=exec\n"
        f"User={os.geteuid()}\n"
        f"ExecStart={directory}/deployment/current/bin/codex-lb {result}\n"
        "Environment=PYTHONDONTWRITEBYTECODE=1\n"
        "NoNewPrivileges=yes\n"
        "PrivateNetwork=yes\n"
        "RuntimeMaxSec=300\n"
    )
    command = python_driver._command

    def run(args: list[str], temp: Path, *, timeout: int = 600) -> bytes:
        if args[0] == "/usr/bin/systemctl":
            assert args[-1] == unit
            args = ["/usr/bin/sudo", "-n", *args]
        return command(args, temp, timeout=timeout)

    monkeypatch.setattr(python_driver, "_command", run)
    ctl = ["/usr/bin/sudo", "-n", "/usr/bin/systemctl", "--system", "--no-pager"]
    # A system unit must not reference a runner-writable unit definition.
    assert not runtime.exists() and not runtime.is_symlink()
    definition = source.read_bytes()
    _run("/usr/bin/sudo", "-n", "/usr/bin/install", "-m", "0644", source, runtime)
    try:
        _run(*ctl, "daemon-reload")
        _run(*ctl, "start", unit)
        yield result
    finally:
        try:
            _run(*ctl, "stop", unit)
        finally:
            assert not runtime.is_symlink() and runtime.stat().st_uid == 0 and runtime.read_bytes() == definition
            _run("/usr/bin/sudo", "-n", "/usr/bin/unlink", runtime)
            _run(*ctl, "daemon-reload")


def _await_version(result: Path, expected: str) -> None:
    until = time.monotonic() + 15
    while time.monotonic() < until:
        if result.is_file() and result.read_text() == expected:
            return
        time.sleep(0.1)
    pytest.fail(f"Expected the service to run {expected}")


@pytest.mark.parametrize("kind", ["python", "uv"])
def test_switch_and_rollback_systemd_service(kind: Literal["python", "uv"], monkeypatch: pytest.MonkeyPatch) -> None:
    executable = shutil.which("uv")
    assert executable
    uv = Path(executable).resolve()
    base = Path(sys.executable).resolve()
    unit = f"lb-ci-{uuid.uuid4().hex}.service"
    # Keep the interpreter's absolute path short enough for a native shebang.
    with tempfile.TemporaryDirectory(prefix="lb-ci-", dir="/tmp") as scratch:
        directory = Path(scratch)
        root = directory / "deployment"
        bootstrap = root / "versions" / "bootstrap"
        first = _wheel(directory / "first", "0.1.0")
        next_wheel = _wheel(directory / "new", "0.2.0")
        # Bootstrap follows the documented manual procedure. The updater
        # never changes permissions inside an operator-provisioned environment.
        _run(base, "-I", "-m", "venv", bootstrap)
        _run(bootstrap / "bin/python", "-I", "-m", "pip", "--isolated", "install", "--no-index", "--no-deps", first)
        (root / "current").symlink_to(bootstrap)
        config = PythonConfig(driver=kind, root=root, python=base, unit=unit, uv=uv if kind == "uv" else None)
        driver = PythonDriver(config)
        old, safety = directory / "old", directory / "safety"
        old.mkdir(mode=0o700)
        safety.mkdir(mode=0o700)
        with _service(directory, unit, monkeypatch) as result:
            _await_version(result, "0.1.0")
            driver.stage("0.2.0", next_wheel.name, next_wheel.parent)
            if kind == "uv":
                lock = next((root / "versions").glob("lb-*/.lock"))
                assert lock.stat().st_mode & 0o777 == 0o600
            driver.capture(old)
            assert driver.captured_version(old) == "0.1.0"
            assert driver.captured_version(next_wheel.parent) == "0.2.0"
            for point, version in ((next_wheel.parent, "0.2.0"), (old, "0.1.0"), (safety, "0.2.0"), (old, "0.1.0")):
                driver.ensure_available(point)
                driver.stop()
                result.unlink()
                driver.activate(point)
                _await_version(result, version)
                if point == next_wheel.parent:
                    driver.capture(safety)
                    driver.discard(point)
                    assert driver.available(safety)
            driver.discard(safety)
            driver.discard(old)
            assert driver.storage() == 0
            assert (root / "current").resolve() == bootstrap
            _run("/usr/bin/systemctl", "is-active", "--quiet", unit)
