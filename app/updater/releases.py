"""Select published stable/beta releases and stage verified artifacts for a local driver."""

from __future__ import annotations

import gzip
import io
import os
import re
import stat
import tarfile
import zipfile
import zlib
from email.parser import BytesHeaderParser
from pathlib import Path
from typing import Literal

from app.updater import artifacts

_NUMBER = r"(0|[1-9][0-9]*)"
_VERSION = re.compile(rf"v?{_NUMBER}\.{_NUMBER}\.{_NUMBER}(?:(?:-beta\.|b)([1-9][0-9]*))?")
_SUMS = "SHA256SUMS.txt"
_MIB = 1024 * 1024


def canonical_version(version: str) -> str:
    """Accept the installed PEP 440 beta spelling and the release workflow's version or tag."""
    if not isinstance(version, str) or len(version) > 64 or not (match := _VERSION.fullmatch(version)):
        raise ValueError("Expected X.Y.Z or X.Y.Z-beta.N")
    base = ".".join(match.group(1, 2, 3))
    result = f"{base}-beta.{match[4]}" if match[4] else base
    if len(result) > 64:
        raise ValueError("Version exceeds the dashboard limit")
    return result


def _order(version: str) -> tuple[int, int, int, bool, int]:
    base, _, serial = canonical_version(version).partition("-beta.")
    major, minor, patch = map(int, base.split("."))
    return major, minor, patch, not serial, int(serial or 0)


def is_newer(candidate: str, current: str) -> bool:
    return _order(candidate) > _order(current)


def _published(release: dict[str, object]) -> str | None:
    tag = release.get("tag_name")
    published = release.get("published_at")
    if not isinstance(tag, str) or release.get("draft") is not False or not isinstance(published, str) or not published:
        return None
    try:
        version = canonical_version(tag)
    except ValueError:
        return None
    if tag != f"v{version}" or release.get("prerelease") is not ("-beta." in version):
        return None
    if release.get("html_url") != f"{artifacts.SOURCE}/releases/tag/{tag}":
        return None
    return version


def latest(channel: Literal["stable", "beta"]) -> str:
    if channel not in ("stable", "beta"):
        raise ValueError("Unsupported release channel")
    endpoint = f"{artifacts.API}/releases"
    stable = _published(artifacts.record(artifacts.decode(artifacts.fetch(f"{endpoint}/latest"))))
    if stable is None or "-beta." in stable:
        raise RuntimeError("No official stable release available")
    if channel == "stable":
        return stable
    recent = artifacts.records(artifacts.decode(artifacts.fetch(f"{endpoint}?per_page=100", limit=4 * _MIB)))
    versions = [v for release in recent if (v := _published(release))]
    return max([stable, *versions], key=_order)


def _asset(assets: list[dict[str, object]], version: str, name: str, limit: int) -> bytes:
    matches = [item for item in assets if item.get("name") == name]
    if len(matches) != 1:
        raise RuntimeError("Missing or duplicate release asset")
    asset = matches[0]
    url = f"{artifacts.SOURCE}/releases/download/v{version}/{name}"
    size = asset.get("size")
    if type(size) is not int or not 0 < size <= limit or asset.get("state") != "uploaded":
        raise RuntimeError("Invalid release asset metadata")
    if asset.get("browser_download_url") != url:
        raise RuntimeError("Unexpected release asset location")
    data = artifacts.fetch(url, limit=size, accept="application/octet-stream")
    if len(data) != size or asset.get("digest") != artifacts.digest(data):
        raise RuntimeError("Release asset digest mismatch")
    return data


def _safe(name: str) -> bool:
    return not re.search(r"[:\\\x00-\x1f]", name) and all(part not in ("", ".", "..") for part in name.split("/"))


def _wheel(data: bytes, version: str) -> None:
    expected = f"codexlb_up-{version}.dist-info/METADATA"
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if len(entries) > 5000 or sum(item.file_size for item in entries) > 128 * _MIB:
            raise RuntimeError("Oversized wheel")
        if len({i.filename.casefold() for i in entries}) != len(entries) or any(
            not _safe(i.orig_filename)
            or stat.S_ISLNK(i.external_attr >> 16)
            or i.compress_type not in (zipfile.ZIP_DEFLATED, zipfile.ZIP_STORED)
            for i in entries
        ):
            raise RuntimeError("Unsafe wheel entry")
        if [i.filename for i in entries if i.filename.endswith(".dist-info/METADATA")] != [expected]:
            raise RuntimeError("Unexpected wheel identity")
        with archive.open(expected) as stream:
            raw = stream.read(_MIB + 1)
        meta = BytesHeaderParser().parsebytes(raw)
        if (
            len(raw) > _MIB
            or meta.defects
            or meta.get_all("Name") != ["codexLB-up"]
            or meta.get_all("Version") != [version]
            or any("@" in dep or "://" in dep for dep in meta.get_all("Requires-Dist", []))
        ):
            raise RuntimeError("Wheel metadata mismatch")


def _chart(data: bytes, version: str) -> None:
    with gzip.GzipFile(fileobj=io.BytesIO(data)) as source:
        raw = source.read(24 * _MIB + 1)
    if len(raw) > 24 * _MIB:
        raise RuntimeError("Oversized Helm chart")
    chart: bytes | None = None
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:") as archive:
        for index, item in enumerate(archive):
            if index >= 2000 or not _safe(item.name) or not item.name.startswith("codex-lb/"):
                raise RuntimeError("Unsafe Helm chart path")
            if item.type != tarfile.REGTYPE or item.sparse or item.linkname:
                raise RuntimeError("Unexpected Helm chart entry")
            if item.name == "codex-lb/Chart.yaml":
                if chart is not None or not 0 < item.size < 65536:
                    raise RuntimeError("Invalid Helm chart metadata")
                chart = raw[item.offset_data : item.offset_data + item.size]
    if chart is None:
        raise RuntimeError("Missing Helm chart metadata")
    for key, value in (("name", "codex-lb"), ("version", version), ("appVersion", version)):
        if re.findall(rf"^{key}: (.*)$", chart.decode(), re.MULTILINE) != [value]:
            raise RuntimeError("Helm chart identity mismatch")


def _stage(directory: Path, name: str, data: bytes) -> None:
    directory.mkdir(mode=0o700, exist_ok=True)
    info = directory.lstat()
    if not stat.S_ISDIR(info.st_mode) or directory.is_junction() or any(directory.iterdir()):
        raise RuntimeError("Expected an empty private release directory")
    if os.name == "posix" and (info.st_uid != os.geteuid() or info.st_mode & 0o077):
        raise RuntimeError("Release directory is not private")
    with (directory / name).open("xb") as stream:
        stream.write(data)


def checked_hash(checksums: bytes, name: str, data: bytes) -> str:
    hashes: dict[bytes, bytes] = {}
    for line in checksums.splitlines():
        match = re.fullmatch(rb"([0-9a-f]{64})  ([A-Za-z0-9_.-]+)", line)
        if not match or match[2] in hashes:
            raise RuntimeError("Invalid release checksum list")
        hashes[match[2]] = match[1]
    digest = artifacts.digest(data)[7:]
    if hashes.get(name.encode()) != digest.encode():
        raise RuntimeError("Release checksum mismatch")
    return digest


def prepare(version: str, driver: str, directory: Path) -> str:
    """Return a staged wheel basename or a pinned image. Helm additionally stages the chart."""
    version = canonical_version(version)
    if driver not in ("python", "uv", "compose", "docker", "portainer", "helm"):
        raise ValueError("Unsupported deployment driver")
    release = artifacts.record(artifacts.decode(artifacts.fetch(f"{artifacts.API}/releases/tags/v{version}")))
    if _published(release) != version:
        raise RuntimeError("Release is unavailable or does not match the requested version")
    if driver in ("compose", "docker", "portainer"):
        return artifacts.image_reference(version)
    assets = artifacts.records(release.get("assets"))
    pep440 = version.replace("-beta.", "b")
    helm = driver == "helm"
    name = f"codex-lb-{version}.tgz" if helm else f"codexlb_up-{pep440}-py3-none-any.whl"
    checksums = _asset(assets, version, _SUMS, 16384)
    data = _asset(assets, version, name, (4 if helm else 32) * _MIB)
    checked_hash(checksums, name, data)
    try:
        if helm:
            _chart(data, version)
        else:
            _wheel(data, pep440)
    except (EOFError, OSError, ValueError, RuntimeError, tarfile.TarError, zipfile.BadZipFile, zlib.error):
        raise RuntimeError("Release package identity or structure is invalid") from None
    result = artifacts.image_reference(version) if helm else name
    try:
        _stage(directory, name, data)
        if not helm:
            with (directory / _SUMS).open("xb") as stream:
                stream.write(checksums)
    except OSError:
        raise RuntimeError("Could not stage verified release package") from None
    return result
