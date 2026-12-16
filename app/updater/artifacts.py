"""Anonymous, bounded downloads for the fork's release assets and GHCR manifests."""

from __future__ import annotations

import hashlib
import json
import re
import time
from http.client import HTTPException, HTTPSConnection
from urllib.parse import urlsplit

REPOSITORY = "Lok3rn3t/codexLB-up"
SOURCE = f"https://github.com/{REPOSITORY}"
API = f"https://api.github.com/repos/{REPOSITORY}"
_IMAGE = REPOSITORY.lower()
_REGISTRY = f"https://ghcr.io/v2/{_IMAGE}"
_REDIRECT = {"github.com": "release-assets.githubusercontent.com", "ghcr.io": "pkg-containers.githubusercontent.com"}
_INDEX = "application/vnd.oci.image.index.v1+json"
_MANIFEST = "application/vnd.oci.image.manifest.v1+json"
_CONFIG = "application/vnd.oci.image.config.v1+json"
_LAYER = "application/vnd.oci.image.layer.v1.tar+gzip"
_SHA = re.compile(r"sha256:[a-f0-9]{64}")
_MIB = 1024 * 1024


def require(condition: object, message: str) -> None:
    if not condition:
        raise RuntimeError(message)


def digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def fetch(url: str, *, limit: int = 2 * _MIB, accept: str = "application/json", token: str = "") -> bytes:
    """Never use environment credentials or send the anonymous pull token to a CDN."""
    headers = {"User-Agent": "codex-lb-updater", "Accept": accept}
    expected = urlsplit(url).netloc
    require(expected in {"api.github.com", "github.com", "ghcr.io"}, "Unexpected release host")
    if token:
        require(expected == "ghcr.io", "Invalid pull token destination")
        headers["Authorization"] = f"Bearer {token}"
    deadline = time.monotonic() + 30
    try:
        for _ in range(2):
            parts = urlsplit(url)
            require(parts.scheme == "https" and parts.netloc == expected and not parts.fragment, "Invalid release URL")
            connection = HTTPSConnection(expected, timeout=10)
            try:
                path = parts.path + ("?" + parts.query if parts.query else "")
                connection.request("GET", path, headers=headers)
                with connection.getresponse() as response:
                    if response.status in (301, 302, 303, 307, 308) and expected in _REDIRECT:
                        url = response.getheader("Location", "")
                        expected = _REDIRECT[expected]
                        headers.pop("Authorization", None)
                        continue
                    require(response.status == 200, "Release request failed")
                    size = response.getheader("Content-Length")
                    require(size is None or 0 < int(size) <= limit, "Invalid release response length")
                    data = bytearray()
                    while chunk := response.read1(min(65536, limit + 1 - len(data))):
                        data.extend(chunk)
                        require(len(data) <= limit and time.monotonic() <= deadline, "Release response exceeded limits")
                    require(data and (size is None or len(data) == int(size)), "Truncated release response")
                    declared = response.getheader("Docker-Content-Digest")
                    raw = bytes(data)
                    require(declared is None or declared == digest(raw), "Registry digest mismatch")
                    return raw
            finally:
                connection.close()
    except (HTTPException, OSError, ValueError, OverflowError):
        raise RuntimeError("Could not download official release data") from None
    raise RuntimeError("Invalid release redirect")


def _unique(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result = dict(pairs)
    require(len(result) == len(pairs), "Duplicate release metadata field")
    return result


def decode(raw: bytes) -> object:
    try:
        return json.loads(raw, object_pairs_hook=_unique)
    except (ValueError, RecursionError):
        raise RuntimeError("Invalid release metadata") from None


def record(value: object) -> dict[str, object]:
    if not isinstance(value, dict):
        raise RuntimeError("Missing release metadata")
    return value


def records(value: object) -> list[dict[str, object]]:
    if not isinstance(value, list):
        raise RuntimeError("Invalid release list")
    return [record(item) for item in value]


def _checked(descriptor: dict[str, object], kind: str) -> tuple[str, int]:
    key, size = descriptor.get("digest"), descriptor.get("size")
    require(
        descriptor.get("mediaType") == kind and "urls" not in descriptor and "data" not in descriptor,
        "Unexpected OCI descriptor",
    )
    if not isinstance(key, str) or not _SHA.fullmatch(key) or type(size) is not int or size <= 0:
        raise RuntimeError("Invalid OCI descriptor")
    return key, size


def _descriptor(descriptor: dict[str, object], kind: str, token: str) -> dict[str, object]:
    key, size = _checked(descriptor, kind)
    require(size <= 2 * _MIB, "Oversized OCI metadata")
    path = "manifests" if kind == _MANIFEST else "blobs"
    raw = fetch(f"{_REGISTRY}/{path}/{key}", token=token, accept=kind, limit=size)
    require(len(raw) == size and digest(raw) == key, "OCI descriptor mismatch")
    return record(decode(raw))


def image_reference(version: str) -> str:
    # A fully qualified ref avoids resolving a same-named branch. GitHub peels annotated tags.
    revision = fetch(f"{API}/commits/refs%2Ftags%2Fv{version}", accept="application/vnd.github.sha", limit=40)
    require(re.fullmatch(b"[0-9a-f]{40}", revision), "Invalid release tag commit")
    auth = fetch(f"https://ghcr.io/token?service=ghcr.io&scope=repository:{_IMAGE}:pull", limit=65536)
    token = record(decode(auth)).get("token")
    if not isinstance(token, str) or not re.fullmatch(r"[!-~]+", token):
        raise RuntimeError("Could not obtain anonymous pull token")
    raw = fetch(f"{_REGISTRY}/manifests/{version}", token=token, accept=_INDEX)
    key = digest(raw)
    require(fetch(f"{_REGISTRY}/manifests/{key}", token=token, accept=_INDEX) == raw, "OCI index changed")
    index = record(decode(raw))
    require(index.get("mediaType") == _INDEX and index.get("schemaVersion") == 2, "Invalid OCI index")
    seen: set[str] = set()
    for entry in records(index.get("manifests")):
        platform = record(entry.get("platform"))
        arch = platform.get("architecture")
        if arch == platform.get("os") == "unknown":
            require(
                record(entry.get("annotations")).get("vnd.docker.reference.type") == "attestation-manifest",
                "Unknown OCI manifest",
            )
            continue
        if not isinstance(arch, str) or platform.get("os") != "linux" or arch not in ("amd64", "arm64") or arch in seen:
            raise RuntimeError("Unexpected OCI platform")
        manifest = _descriptor(entry, _MANIFEST, token)
        require(manifest.get("mediaType") == _MANIFEST and manifest.get("schemaVersion") == 2, "Invalid OCI manifest")
        config = _descriptor(record(manifest.get("config")), _CONFIG, token)
        require(config.get("os") == "linux" and config.get("architecture") == arch, "OCI platform mismatch")
        layers = records(manifest.get("layers"))
        ids = record(config.get("rootfs")).get("diff_ids")
        require(
            isinstance(ids, list)
            and len(ids) == len(layers) > 0
            and all(isinstance(i, str) and _SHA.fullmatch(i) for i in ids),
            "Invalid OCI layers",
        )
        for layer in layers:
            _checked(layer, _LAYER)
        labels = record(record(config.get("config")).get("Labels"))
        for field, value in (("source", SOURCE), ("version", version), ("revision", revision.decode("ascii"))):
            require(labels.get("org.opencontainers.image." + field) == value, "OCI release identity mismatch")
        seen.add(arch)
    require(seen == {"amd64", "arm64"}, "Incomplete OCI index")
    return f"ghcr.io/{_IMAGE}@{key}"
