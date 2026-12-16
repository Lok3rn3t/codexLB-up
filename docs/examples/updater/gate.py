#!/usr/bin/python3 -I
"""One root-owned switch for the Nginx server in nginx.conf. Run only on Linux."""

from __future__ import annotations

import os
import stat
import sys
from http.client import HTTPConnection, HTTPException
from pathlib import Path

DIRECTORY = Path("/var/lib/codex-lb-gate")
MARK = b"codex-lb-nginx-gate-v1\n"
PORT = 9468


def require(condition: object) -> None:
    if not condition:
        raise RuntimeError("Unsafe or inconsistent traffic gate")


def open_directory() -> int:
    if os.name != "posix":
        raise RuntimeError("Linux required")
    require(os.geteuid() == 0)
    require(DIRECTORY.is_absolute() and DIRECTORY != DIRECTORY.parent and DIRECTORY.resolve(strict=True) == DIRECTORY)
    for path in (*reversed(DIRECTORY.parents), DIRECTORY):
        info = path.lstat()
        require(stat.S_ISDIR(info.st_mode) and info.st_uid == 0 and not info.st_mode & 0o022)
    require(stat.S_IMODE(info.st_mode) == 0o755)
    return os.open(DIRECTORY, os.O_DIRECTORY | os.O_RDONLY | os.O_NOFOLLOW)


def state(directory: int) -> str:
    if os.name != "posix":
        raise RuntimeError("Linux required")
    names = os.listdir(directory)
    require(names in (["open"], ["closed"]))
    name = names[0]
    fd = os.open(name, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK, dir_fd=directory)
    try:
        info = os.fstat(fd)
        require(stat.S_ISREG(info.st_mode) and info.st_uid == 0 and info.st_nlink == 1)
        require(stat.S_IMODE(info.st_mode) == 0o600 and os.read(fd, len(MARK) + 1) == MARK)
    finally:
        os.close(fd)
    return name


def verify(name: str) -> None:
    # The second listener in the same server block exercises the actual rewrite rule.
    connection = HTTPConnection("127.0.0.1", PORT, timeout=3)
    try:
        connection.request("GET", "/", headers={"Connection": "close"})
        result = connection.getresponse()
        require(result.getheader("X-Codex-Update-Gate") == "v1")
        require(result.status == (204 if name == "open" else 503))
    finally:
        connection.close()


def switch(directory: int, current: str, target: str) -> None:
    require(state(directory) == current)
    os.replace(current, target, src_dir_fd=directory, dst_dir_fd=directory)
    os.fsync(directory)
    require(state(directory) == target)
    verify(target)


def run(directory: int, action: str) -> None:
    if os.name != "posix":
        raise RuntimeError("Linux required")
    import fcntl

    fcntl.flock(directory, fcntl.LOCK_EX | fcntl.LOCK_NB)
    if action == "init":
        require(not os.listdir(directory))
        flags = os.O_CREAT | os.O_EXCL | os.O_WRONLY | os.O_NOFOLLOW
        fd = os.open("closed", flags, 0o600, dir_fd=directory)
        try:
            require(os.write(fd, MARK) == len(MARK))
            os.fsync(fd)
        finally:
            os.close(fd)
        os.fsync(directory)
        require(state(directory) == "closed")
    elif action == "check":
        name = state(directory)
        verify(name)
        print(name)
    elif action == "fence":
        # Never adopt an existing maintenance window and accidentally reopen it later.
        switch(directory, "open", "closed")
    elif action == "unfence":
        require(state(directory) == "closed")
        verify("closed")
        try:
            switch(directory, "closed", "open")
        except BaseException:
            # Reverse an unverified opening. Never undo a failed fence.
            if state(directory) == "open":
                switch(directory, "open", "closed")
            raise
    else:
        raise ValueError("Unknown action")


def main() -> None:
    try:
        require(len(sys.argv) == 2)
        directory = open_directory()
        try:
            run(directory, sys.argv[1])
        finally:
            os.close(directory)
    except (OSError, RuntimeError, HTTPException, ValueError):
        sys.exit("Gate check failed. Keep traffic isolated and inspect the local gate and Nginx.")


if __name__ == "__main__":
    main()
