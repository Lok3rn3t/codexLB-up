from __future__ import annotations

import hashlib
import io
import json
import tarfile
import zipfile
from pathlib import Path
from unittest.mock import MagicMock

import pytest

from app.updater import artifacts, releases

pytestmark = pytest.mark.unit
API = "https://api.github.com/repos/Lok3rn3t/codexLB-up"
SOURCE = "https://github.com/Lok3rn3t/codexLB-up"
GHCR = "https://ghcr.io/v2/lok3rn3t/codexlb-up"
BETA = "1.2.3-beta.12"
WHEEL = "codexlb_up-1.2.3b12-py3-none-any.whl"
CHART = f"codex-lb-{BETA}.tgz"
TAG = f"{API}/releases/tags/v{BETA}"
DOWNLOAD = f"{SOURCE}/releases/download/v{BETA}"


def _digest(data: bytes) -> str:
    return "sha256:" + hashlib.sha256(data).hexdigest()


def _json(data: object) -> bytes:
    return json.dumps(data).encode()


@pytest.fixture
def web(monkeypatch: pytest.MonkeyPatch) -> dict[str, bytes]:
    pages: dict[str, bytes] = {}

    def get(url: str, **kwargs: object) -> bytes:
        return pages[url]

    monkeypatch.setattr(artifacts, "fetch", get)
    return pages


def _release(version: str, **changes: object) -> dict[str, object]:
    return {
        "tag_name": f"v{version}",
        "published_at": "2026-01-01T00:00:00Z",
        "draft": False,
        "prerelease": "-beta." in version,
        "html_url": f"{SOURCE}/releases/tag/v{version}",
        **changes,
    }


def test_version_order() -> None:
    assert releases.canonical_version("v1.2.3") == "1.2.3"
    assert releases.canonical_version("1.2.3b12") == BETA
    assert not releases.is_newer(BETA, "1.2.3b12")
    sequence = ["0.0.0", "1.2.2", "1.2.3b2", BETA, "1.2.3", "1.2.10-beta.1", "1.10.0", "2.0.0"]
    for current, candidate in zip(sequence, sequence[1:], strict=False):
        assert releases.is_newer(candidate, current)
        assert not releases.is_newer(current, candidate)


@pytest.mark.parametrize(
    "invalid",
    [
        "",
        "1.2",
        "1.02.3",
        "1.2.٣",
        "1.2.3\n",
        "1.2.3+local",
        "1.2.3-beta.0",
        "1.2.3b01",
        "1.2.3b" + "1" * 58,
        "1.2.3-rc.1",
        "../1.2.3",
        "v1.2.3?x=y",
    ],
)
def test_bad_versions_never_contact_registry(invalid: str, web: dict[str, bytes], tmp_path: Path) -> None:
    with pytest.raises(ValueError):
        releases.prepare(invalid, "compose", tmp_path)
    with pytest.raises(ValueError):
        releases.is_newer("1.2.3", invalid)


def test_channels_filter_unpublished_wrong_and_unsupported_releases(web: dict[str, bytes]) -> None:
    web[f"{API}/releases/latest"] = _json(_release("1.2.2"))
    web[f"{API}/releases?per_page=100"] = _json(
        [
            _release("1.2.3-beta.2"),
            _release("1.2.4", draft=True),
            _release("1.2.5", published_at=None),
            _release("1.2.6-beta.1", prerelease=False),
            _release("1.2.7", prerelease=True),
            _release("1.3.0", html_url="https://github.com/another/project/releases/tag/v1.3.0"),
            _release("1.4.0b9", prerelease=True),
            _release("1.5.0-rc.1", prerelease=True),
            _release(BETA),
        ]
    )
    assert releases.latest("stable") == "1.2.2"
    assert releases.latest("beta") == BETA
    web[f"{API}/releases/latest"] = _json(_release("1.2.3"))
    assert releases.latest("beta") == "1.2.3"
    web[f"{API}/releases/latest"] = _json(_release(BETA))
    with pytest.raises(RuntimeError):
        releases.latest("stable")


def _wheel(name: str = "codexLB-up", version: str = "1.2.3b12") -> bytes:
    data = io.BytesIO()
    with zipfile.ZipFile(data, "w") as archive:
        archive.writestr("codexlb_up-1.2.3b12.dist-info/METADATA", f"Name: {name}\nVersion: {version}\n")
    return data.getvalue()


def _chart(version: str = BETA) -> bytes:
    data = io.BytesIO()
    content = f"name: codex-lb\nversion: {version}\nappVersion: {version}\n".encode()
    with tarfile.open(mode="w:gz", fileobj=data) as archive:
        item = tarfile.TarInfo("codex-lb/Chart.yaml")
        item.size = len(content)
        archive.addfile(item, io.BytesIO(content))
    return data.getvalue()


def _publish(web: dict[str, bytes], name: str, data: bytes, sums: bytes | None = None) -> None:
    assets = []
    if sums is None:
        sums = f"{_digest(data)[7:]}  {name}\n".encode()
    for filename, body in ((name, data), ("SHA256SUMS.txt", sums)):
        url = f"{DOWNLOAD}/{filename}"
        web[url] = body
        assets.append(
            {
                "name": filename,
                "size": len(body),
                "digest": _digest(body),
                "state": "uploaded",
                "browser_download_url": url,
            }
        )
    web[TAG] = _json(_release(BETA, assets=assets))


@pytest.mark.parametrize("driver", ["uv", "python"])
def test_stage_verified_wheel_exclusively(driver: str, web: dict[str, bytes], tmp_path: Path) -> None:
    data = _wheel()
    _publish(web, WHEEL, data)
    dest = tmp_path / "release"
    assert releases.prepare("1.2.3b12", driver, dest) == WHEEL
    assert (dest / WHEEL).read_bytes() == data
    assert (dest / "SHA256SUMS.txt").read_bytes() == web[f"{DOWNLOAD}/SHA256SUMS.txt"]
    with pytest.raises(RuntimeError):
        releases.prepare(BETA, driver, dest)
    assert (dest / WHEEL).read_bytes() == data


@pytest.mark.parametrize(
    "case",
    [
        "wrong-tag",
        "draft",
        "prerelease",
        "source",
        "cdn",
        "duplicate",
        "checksum",
        "corrupt-wheel",
        "corrupt-sums",
        "wrong-name",
        "wrong-version",
        "direct-url",
        "invalid-zip",
    ],
)
def test_bad_assets_do_not_stage(case: str, web: dict[str, bytes], tmp_path: Path) -> None:
    raw = {
        "wrong-name": _wheel("codex-lb"),
        "wrong-version": _wheel(version="1.2.3"),
        "direct-url": _wheel(version="1.2.3b12\nRequires-Dist: dependency @ https://example.invalid/untrusted.whl"),
        "invalid-zip": b"not a wheel",
    }.get(case, _wheel())
    _publish(web, WHEEL, raw, b"wrong checksum" if case == "checksum" else None)
    release = json.loads(web[TAG])
    assets = release["assets"]
    match case:
        case "wrong-tag":
            release["tag_name"] = "v1.2.4"
        case "draft":
            release["draft"] = True
        case "prerelease":
            release["prerelease"] = False
        case "source":
            release["html_url"] = "https://github.com/other/repo/releases/tag/v" + BETA
        case "cdn":
            assets[0]["browser_download_url"] = "https://example.invalid/bad.whl"
        case "duplicate":
            assets.append(assets[0])
        case "corrupt-wheel":
            assets[0]["digest"] = "sha256:" + "0" * 64
        case "corrupt-sums":
            assets[1]["digest"] = "sha256:" + "0" * 64
    web[TAG] = _json(release)
    with pytest.raises(RuntimeError):
        releases.prepare(BETA, "uv", tmp_path / "package")
    assert not list(tmp_path.iterdir())


def _registry(web: dict[str, bytes], case: str = "") -> str:
    def descriptor(kind: str, raw: bytes) -> dict[str, object]:
        path = "blobs" if kind == "config" else "manifests"
        web[f"{GHCR}/{path}/{_digest(raw)}"] = raw
        return {"digest": _digest(raw), "size": len(raw), "mediaType": f"application/vnd.oci.image.{kind}.v1+json"}

    web[TAG] = _json(_release(BETA))
    web[f"{API}/commits/refs%2Ftags%2Fv{BETA}"] = b"a" * 40
    web["https://ghcr.io/token?service=ghcr.io&scope=repository:lok3rn3t/codexlb-up:pull"] = b'{"token":"public"}'
    manifests = []
    for arch in ("amd64", "arm64"):
        labels = {"source": SOURCE, "version": BETA, "revision": "a" * 40}
        if arch == "arm64" and case in labels:
            labels[case] = "unexpected"
        image = {"Labels": {f"org.opencontainers.image.{k}": v for k, v in labels.items()}}
        platform = {"os": "linux", "architecture": arch}
        root = {"type": "layers", "diff_ids": [_digest(b"raw layer")]}
        config = descriptor("config", _json({**platform, "config": image, "rootfs": root}))
        if arch == "arm64" and case == "config":
            web[f"{GHCR}/blobs/{config['digest']}"] = b"tampered"
        layer: dict[str, object] = {
            "mediaType": "application/vnd.oci.image.layer.v1.tar+gzip",
            "size": 22,
            "digest": _digest(b"layer"),
        }
        if case == "foreign":
            layer["urls"] = ["https://example.invalid/layer"]
        manifest = descriptor(
            "manifest",
            _json(
                {
                    "schemaVersion": 2,
                    "config": config,
                    "layers": [layer],
                    "mediaType": "application/vnd.oci.image.manifest.v1+json",
                }
            ),
        )
        manifests.append({**manifest, "platform": platform})
    if case == "missing":
        manifests.pop()
    elif case == "duplicate":
        manifests.append(manifests[0])
    raw = _json({"mediaType": "application/vnd.oci.image.index.v1+json", "schemaVersion": 2, "manifests": manifests})
    web[f"{GHCR}/manifests/{BETA}"] = raw
    web[f"{GHCR}/manifests/{_digest(raw)}"] = b"changed" if case == "index" else raw
    return "ghcr.io/lok3rn3t/codexlb-up@" + _digest(raw)


@pytest.mark.parametrize("driver", ["docker", "compose", "portainer", "helm"])
def test_pin_both_architectures(driver: str, web: dict[str, bytes], tmp_path: Path) -> None:
    expected = _registry(web)
    raw = _chart()
    _publish(web, CHART, raw)
    dest = tmp_path / "verified"
    assert releases.prepare(BETA, driver, dest) == expected
    if driver == "helm":
        assert (dest / CHART).read_bytes() == raw
    else:
        assert not dest.exists()


@pytest.mark.parametrize(
    "case", ["revision", "source", "version", "missing", "duplicate", "config", "index", "chart", "foreign"]
)
def test_invalid_image_or_chart_cannot_be_staged(case: str, web: dict[str, bytes], tmp_path: Path) -> None:
    _registry(web, case)
    _publish(web, CHART, _chart("1.2.3" if case == "chart" else BETA))
    with pytest.raises(RuntimeError):
        releases.prepare(BETA, "helm", tmp_path / "verified")
    assert not list(tmp_path.iterdir())


def _response(code: int, body: bytes, **headers: str) -> MagicMock:
    connection = MagicMock()
    response = connection.getresponse.return_value.__enter__.return_value
    response.status = code
    response.getheader.side_effect = headers.get
    response.read1.side_effect = io.BytesIO(body).read
    return connection


def test_duplicate_checksums_are_ambiguous(web: dict[str, bytes], tmp_path: Path) -> None:
    raw = _wheel()
    checksum = f"{_digest(raw)[7:]}  {WHEEL}\n".encode()
    _publish(web, WHEEL, raw, checksum * 2)
    with pytest.raises(RuntimeError):
        releases.prepare(BETA, "python", tmp_path)
    assert not list(tmp_path.iterdir())


def test_redirect_drops_bearer_and_ignores_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GITHUB_TOKEN", "not-for-the-updater")
    redirect = _response(307, b"", Location="https://pkg-containers.githubusercontent.com/blob?sig=private")
    cdn = _response(200, b"blob")
    api = _response(200, b"info")
    monkeypatch.setattr(artifacts, "HTTPSConnection", MagicMock(side_effect=[redirect, cdn, api]))
    assert artifacts.fetch(f"{GHCR}/blobs/value", token="public") == b"blob"
    assert artifacts.fetch(f"{API}/releases/latest") == b"info"
    for connection in (api, cdn):
        assert "Authorization" not in connection.request.call_args.kwargs["headers"]


def test_untrusted_redirect_and_oversized_payload_are_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    redirect = _response(302, b"", Location="https://release-assets.githubusercontent.com.invalid/blob?sig=secret")
    constructor = MagicMock(side_effect=[redirect, _response(200, b"oversized")])
    monkeypatch.setattr(artifacts, "HTTPSConnection", constructor)
    with pytest.raises(RuntimeError) as error:
        artifacts.fetch(f"{DOWNLOAD}/{WHEEL}")
    assert "secret" not in str(error.value) and constructor.call_count == 1
    with pytest.raises(RuntimeError):
        artifacts.fetch(API, limit=3)
