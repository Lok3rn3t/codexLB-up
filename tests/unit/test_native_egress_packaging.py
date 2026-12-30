import json
import tomllib
from pathlib import Path

import pytest
import yaml

from app.core.clients.native_egress import _NATIVE_PROTOCOL_VERSION, _REQUIRED_NATIVE_CAPABILITIES

pytestmark = pytest.mark.unit

_REPO_ROOT = Path(__file__).resolve().parents[2]


def test_python_adapter_matches_shared_native_handshake_fixture() -> None:
    fixture = json.loads(
        (_REPO_ROOT / "crates/codex-lb-protocol/tests/fixtures/handshake-v1.json").read_text(encoding="utf-8")
    )

    assert fixture["client_hello"] == {
        "type": "client_hello",
        "min_protocol_version": _NATIVE_PROTOCOL_VERSION,
        "max_protocol_version": _NATIVE_PROTOCOL_VERSION,
    }
    assert fixture["server_hello"]["protocol_version"] == _NATIVE_PROTOCOL_VERSION
    assert set(fixture["server_hello"]["capabilities"]) == _REQUIRED_NATIVE_CAPABILITIES


@pytest.mark.parametrize("dockerfile_name", ["Dockerfile", "Dockerfile.distroless"])
def test_linux_container_builds_and_installs_locked_native_egress(dockerfile_name: str) -> None:
    dockerfile = (_REPO_ROOT / dockerfile_name).read_text(encoding="utf-8")
    version = tomllib.loads((_REPO_ROOT / "rust-toolchain.toml").read_text(encoding="utf-8"))["toolchain"]["channel"]

    assert "FROM ghcr.io/astral-sh/uv:0.14.0 AS uv-bin" in dockerfile
    assert f"FROM rust:{version}-slim-trixie AS rust-base" in dockerfile
    assert "FROM rust-base AS native-egress-build" in dockerfile
    assert "COPY Cargo.toml Cargo.lock ./" in dockerfile
    assert "COPY crates ./crates" in dockerfile
    assert "cargo build --release --locked --package codex-lb-egress-worker --bin codex-lb-native-egress" in dockerfile
    assert (
        "COPY --from=native-egress-build /tmp/codex-lb-native-egress /usr/local/bin/codex-lb-native-egress"
    ) in dockerfile

    runtime = dockerfile.rsplit(" AS runtime", maxsplit=1)[1]
    assert "cargo build" not in runtime
    assert "COPY --from=native-egress-build" in runtime


def test_ci_and_release_refresh_distribution_packages_on_cached_builds() -> None:
    workflows = _REPO_ROOT / ".github" / "workflows"
    stages = {"rust-base", "bun-base", "python-base"}
    for name in ("ci.yml", "release.yml"):
        workflow = yaml.safe_load((workflows / name).read_text(encoding="utf-8"))
        builds = [
            step["with"]
            for job in workflow["jobs"].values()
            for step in job.get("steps", [])
            if step.get("uses", "").startswith("docker/build-push-action@")
        ]
        [build] = [settings for settings in builds if settings.get("file") == "Dockerfile"]
        assert build["pull"] is True
        assert set(build["no-cache-filters"].split()) == stages

    ci = (workflows / "ci.yml").read_text(encoding="utf-8")
    command = next(
        line for line in ci.splitlines() if "docker buildx build" in line and "Dockerfile.distroless" in line
    )
    assert set(command.split("--no-cache-filter ", 1)[1].split()[0].split(",")) == stages

    for filename in ("Dockerfile", "Dockerfile.distroless"):
        dockerfile = (_REPO_ROOT / filename).read_text(encoding="utf-8")
        for stage in stages:
            selected = dockerfile.split(f" AS {stage}\n", 1)[1].split("\nFROM ", 1)[0]
            if stage == "bun-base":
                assert "apk --no-cache upgrade" in selected
            else:
                assert "apt-get update --error-on=any" in selected
                assert "--no-install-recommends upgrade" in selected
        assert "FROM python-base AS python-build" in dockerfile
        assert "FROM bun-base AS frontend-build" in dockerfile
        if filename == "Dockerfile":
            assert "FROM python-base AS runtime" in dockerfile

    compose = yaml.safe_load((_REPO_ROOT / "docker-compose.yml").read_text(encoding="utf-8"))
    frontend = compose["services"]["frontend"]["build"]["dockerfile_inline"]
    assert frontend.index("apk --no-cache upgrade") < frontend.index("bun install --frozen-lockfile")


def test_dashboard_builds_use_the_declared_bun_version() -> None:
    manifest = json.loads((_REPO_ROOT / "frontend/package.json").read_text(encoding="utf-8"))
    manager, version = manifest["packageManager"].split("@")
    assert manager == "bun" and version
    image = f"FROM oven/bun:{version}-alpine"
    for name in ("Dockerfile", "Dockerfile.distroless", "docker-compose.yml"):
        assert image in (_REPO_ROOT / name).read_text(encoding="utf-8")

    for name in ("ci.yml", "release.yml"):
        workflow = yaml.safe_load((_REPO_ROOT / ".github/workflows" / name).read_text(encoding="utf-8"))
        versions = {
            step["with"]["bun-version"]
            for job in workflow["jobs"].values()
            for step in job.get("steps", [])
            if step.get("uses", "").startswith("oven-sh/setup-bun@")
        }
        assert versions == {version}


def test_native_egress_lockfile_pins_compatible_release_versions() -> None:
    lockfile = (_REPO_ROOT / "Cargo.lock").read_text(encoding="utf-8")

    for name, version in (
        ("reqwest", "0.12.28"),
        ("hyper", "1.13.1"),
        ("hyper-util", "0.1.22"),
        ("rustls", "0.23.49"),
        ("tokio-rustls", "0.26.6"),
        ("hyper-rustls", "0.27.11"),
        ("aws-lc-rs", "1.20.0"),
        ("tokio", "1.55.0"),
    ):
        assert f'name = "{name}"\nversion = "{version}"' in lockfile


def test_native_helper_source_supports_persistent_multiplexed_protocol() -> None:
    protocol = (_REPO_ROOT / "crates/codex-lb-protocol/src/lib.rs").read_text(encoding="utf-8")
    http = (_REPO_ROOT / "crates/codex-lb-egress/src/http.rs").read_text(encoding="utf-8")
    runtime = (_REPO_ROOT / "crates/codex-lb-egress/src/runtime.rs").read_text(encoding="utf-8")
    websocket = (_REPO_ROOT / "crates/codex-lb-egress/src/websocket.rs").read_text(encoding="utf-8")
    worker = (_REPO_ROOT / "crates/codex-lb-egress-worker/src/main.rs").read_text(encoding="utf-8")

    assert "enum NativeCommand" in protocol
    assert "ClientHello" in protocol
    assert "ServerHello" in protocol
    assert "Request(NativeRequest)" in protocol
    assert "WebsocketConnect(NativeWebSocketRequest)" in protocol
    assert "Cancel {" in protocol
    assert "struct ClientPool" in http
    assert "DeflateConfig::default()" in websocket
    assert "ClientConfig::builder_with_provider(provider)" in websocket
    assert ".with_safe_default_protocol_versions()" in websocket
    assert ".with_root_certificates(roots)" in websocket
    assert "is_tls_verification_failure" in websocket
    assert "rustls::Error::InvalidCertificate" in websocket
    assert "tasks.spawn" in runtime
    assert "codex_lb_egress::run_stdio()" in worker


def test_native_egress_pins_codex_websocket_forks() -> None:
    manifest = (_REPO_ROOT / "Cargo.toml").read_text(encoding="utf-8")
    lockfile = (_REPO_ROOT / "Cargo.lock").read_text(encoding="utf-8")

    assert "7a920470d62138955446b64220c7609e46ad770e" in manifest
    assert "e19950ef7828cb311e6d51a6bedcebf0192e055c" in manifest
    assert 'name = "tokio-tungstenite"\nversion = "0.28.0"' in lockfile
    assert 'name = "tungstenite"\nversion = "0.27.0"' in lockfile


def test_application_shutdown_closes_native_helper_before_shared_http_client() -> None:
    source = (_REPO_ROOT / "app/main.py").read_text(encoding="utf-8")

    native_close = source.index("await close_discovered_native_egress_client()")
    http_close = source.index("await close_http_client()")
    assert native_close < http_close
