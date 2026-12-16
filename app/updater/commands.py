"""Host process boundary for the optional Linux updater."""

from __future__ import annotations

import os
import signal
import subprocess
from pathlib import Path
from typing import BinaryIO


def host_environment() -> dict[str, str]:
    """Use the operator account and installed system tools, ignoring the caller's PATH and secrets."""
    return {"PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin", "HOME": str(Path.home())}


def run_hook(
    command: list[str],
    *,
    env: dict[str, str],
    timeout: float,
    cwd: str | None = None,
    output: BinaryIO | None = None,
) -> int:
    with subprocess.Popen(
        command,
        cwd=cwd,
        env=env,
        stdin=subprocess.DEVNULL,
        stdout=output if output is not None else subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=os.name == "posix",
    ) as child:
        try:
            return child.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            # Stop child processes too. A wrapper must not reopen traffic or
            # write more data after the recovery path has started.
            if os.name == "posix":
                os.killpg(child.pid, signal.SIGKILL)
            else:
                child.kill()
            raise
