"""Exercise the real command boundary without operating a service or network gate."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest
from pydantic import ValidationError

from app.updater.operations import Traffic, TrafficConfig

pytestmark = pytest.mark.unit


def _control(script: str) -> Traffic:
    command = (sys.executable, "-I", "-c", script)
    return Traffic(TrafficConfig(gate_argv=command, probe_argv=command, timeout_seconds=5))


def test_traffic_uses_only_fixed_arguments_and_sanitized_environment(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("UPDATER_TEST_SECRET", "not exported")
    log = tmp_path / "steps"
    traffic = _control(
        f"import sys, os; assert 'UPDATER_TEST_SECRET' not in os.environ; "
        f"open({str(log)!r}, 'a').write(sys.argv[-1]+'\\n'); print('1.27.6'); print('v1.27.6')"
    )
    assert traffic.ready() == "1.27.6"
    traffic.fence()
    traffic.drain("1.27.6")
    traffic.resume("1.27.6")
    traffic.verify("1.27.6")
    traffic.unfence()
    assert log.read_text().splitlines() == ["ready", "fence", "drain", "resume", "ready", "unfence"]


@pytest.mark.parametrize(
    "script", ["pass", "print('1.27.6\\n1.28.0')", "print('invalid')", "print('1.27.6\\n' * 10000)"]
)
def test_probe_rejects_missing_inconsistent_or_oversized_replies(script: str) -> None:
    with pytest.raises((RuntimeError, ValueError)):
        _control(script).ready()


def test_control_command_error_or_timeout_never_counts_as_success() -> None:
    with pytest.raises(RuntimeError, match="control failed"):
        _control("raise SystemExit(1)").fence()
    with pytest.raises(RuntimeError, match="timed out"):
        _control("import time; time.sleep(10)")._invoke("drain", 0.2)


def test_commands_reject_an_unbound_executable_and_empty_arguments() -> None:
    for invalid in ((), ("relative",), (sys.executable, ""), (str(Path(sys.executable).parent / ".." / "tool"),)):
        with pytest.raises(ValidationError):
            TrafficConfig(gate_argv=invalid, probe_argv=(os.path.abspath(sys.executable),))
