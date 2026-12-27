"""Conversation archive retention. Also runs offline with only the standard library."""

from __future__ import annotations

import argparse
import os
import re
import stat
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path

DEFAULT_RETENTION_DAYS = 14
MAX_RETENTION_DAYS = 3650
MAX_ARCHIVE_MIB = 1_048_576
_ARCHIVE_NAME = re.compile(r"([0-9]{4}-[0-9]{2}-[0-9]{2})(?:T([0-9]{2}))?\.jsonl(?:\.gz)?")


@dataclass(frozen=True, slots=True)
class ArchiveLimits:
    days: int = DEFAULT_RETENTION_DAYS
    max_mib: int = 0

    def __post_init__(self) -> None:
        if not 0 <= self.days <= MAX_RETENTION_DAYS or not 0 <= self.max_mib <= MAX_ARCHIVE_MIB:
            raise ValueError("Archive limits are outside the supported range")


@dataclass(slots=True)
class ArchiveReport:
    total_files: int = 0
    total_bytes: int = 0
    removed_files: int = 0
    removed_bytes: int = 0
    errors: int = 0


def _bucket_end(name: str, now: datetime) -> datetime | None:
    match = _ARCHIVE_NAME.fullmatch(name)
    if not match:
        return None
    try:
        start = datetime.fromisoformat(match[1]).replace(hour=int(match[2] or 0), tzinfo=UTC)
    except ValueError:
        return None
    if start > now:
        return None
    return start + (timedelta(hours=1) if match[2] else timedelta(days=1))


def _regular_file(info: os.stat_result) -> bool:
    return stat.S_ISREG(info.st_mode) and info.st_nlink == 1


def sweep_archive(
    directory: Path,
    limits: ArchiveLimits,
    *,
    apply: bool = False,
    now: datetime | None = None,
    protected: frozenset[Path] = frozenset(),
) -> ArchiveReport:
    """Estimate or apply the policy using only names and metadata, oldest closed bucket first."""
    report = ArchiveReport()
    now = now or datetime.now(UTC)
    cutoff = now - timedelta(days=limits.days)
    budget = limits.max_mib * 1024 * 1024
    try:
        root = directory.lstat()
    except FileNotFoundError:
        return report
    if not stat.S_ISDIR(root.st_mode) or (os.name == "nt" and directory.is_junction()):
        raise OSError("Expected a real archive directory")

    candidates: list[tuple[datetime, Path, os.stat_result]] = []
    for path in directory.iterdir():
        end = _bucket_end(path.name, now)
        if end is None:
            continue
        try:
            info = path.lstat()
        except FileNotFoundError:
            continue
        except OSError:
            report.errors += 1
            continue
        if not _regular_file(info):
            continue
        report.total_files += 1
        report.total_bytes += info.st_size
        if end <= now and path not in protected:
            candidates.append((end, path, info))

    # Plan against the original snapshot. A failed unlink must not evict a
    # newer file in its place. The next pass will reassess the directory.
    remaining = report.total_bytes
    for end, path, info in sorted(candidates):
        expired = limits.days > 0 and end <= cutoff
        if not expired and (not budget or remaining <= budget):
            break
        remaining -= info.st_size
        if apply:
            try:
                current = path.lstat()
                if (
                    not os.path.samestat(root, directory.lstat())
                    or not _regular_file(current)
                    or not os.path.samestat(info, current)
                    or current.st_size != info.st_size
                    or current.st_mtime_ns != info.st_mtime_ns
                ):
                    continue
                path.unlink()
            except FileNotFoundError:
                continue
            except OSError:
                report.errors += 1
                continue
        report.removed_files += 1
        report.removed_bytes += info.st_size
    return report


def main() -> int:
    parser = argparse.ArgumentParser(description="Preview cleanup of an offline codex-lb conversation archive.")
    parser.add_argument("directory", type=Path, help="The conversation archive directory only")
    parser.add_argument("--days", type=int, default=DEFAULT_RETENTION_DAYS, help="Age in days (default 14, 0 disables)")
    parser.add_argument("--max-mib", type=int, default=0, help="Size target in MiB (default 0, disabled)")
    parser.add_argument("--apply", action="store_true", help="Permanently delete selected files after stopping writers")
    args = parser.parse_args()
    if not args.directory.is_dir():
        parser.error("Archive directory does not exist")
    try:
        report = sweep_archive(args.directory, ArchiveLimits(args.days, args.max_mib), apply=args.apply)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    action = "Removed" if args.apply else "Dry run. Would remove"
    print(
        f"{action} {report.removed_files} of {report.total_files} files "
        f"({report.removed_bytes:,} of {report.total_bytes:,} bytes). Errors: {report.errors}."
    )
    return int(report.errors > 0)


if __name__ == "__main__":
    raise SystemExit(main())
