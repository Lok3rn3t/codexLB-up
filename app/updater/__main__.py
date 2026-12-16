"""Manage one fixed deployment from an independent operator process."""

from __future__ import annotations

import argparse
import hashlib
import os
import stat
from pathlib import Path

import uvicorn

from app.updater.journal import Journal
from app.updater.manager import Manager
from app.updater.operations import Settings
from app.updater.releases import canonical_version
from app.updater.server import create_server
from app.updater.storage import Storage


def _private(path: Path) -> bytes:
    info = path.lstat()
    if path != path.resolve() or not stat.S_ISREG(info.st_mode) or info.st_size > 65536:
        raise ValueError("Invalid operator file")
    if os.name == "posix" and (info.st_uid not in {0, os.geteuid()} or info.st_mode & 0o077):
        raise ValueError("Expected a private operator file")
    return path.read_bytes()


def open_manager(settings: Settings, journal: Journal) -> Manager:
    driver, backups, control = settings.build()
    binding = hashlib.sha256(settings.model_dump_json(include={"deployment", "backup"}).encode()).hexdigest()
    storage = Storage(journal.root, driver, backups)
    return Manager(journal, binding, settings.deployment.driver, storage, control)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("serve", "status", "reconcile"))
    parser.add_argument("--config", type=Path, required=True, help="Absolute path to the private operator JSON file")
    parser.add_argument("--expect-version", help="Required when acknowledging manual recovery")
    args = parser.parse_args()
    if (args.operation == "reconcile") != bool(args.expect_version):
        parser.error("Use --expect-version only with reconcile")
    if os.name != "posix":
        parser.error("Run the deployment operator on a Linux host")
    os.umask(0o077)
    try:
        settings = Settings.model_validate_json(_private(args.config))
        token = _private(settings.token_file).decode("ascii").strip()
        journal = Journal(settings.state_dir)
        try:
            manager = open_manager(settings, journal)
            if args.operation == "serve":
                # For containers or remote peers, terminate HTTPS at a private,
                # operator-managed reverse proxy on the updater host.
                uvicorn.run(
                    create_server(manager, token),
                    host="127.0.0.1",
                    port=settings.port,
                    proxy_headers=False,
                    access_log=False,
                    ws="none",
                    limit_concurrency=16,
                )
            else:
                if args.operation == "reconcile":
                    manager.reconcile(canonical_version(args.expect_version))
                print(manager.status().model_dump_json(by_alias=True, indent=2))
        finally:
            journal.close()
    except Exception as exc:
        parser.exit(1, f"Updater stopped ({type(exc).__name__}). Check the private configuration and workload.\n")


if __name__ == "__main__":
    main()
