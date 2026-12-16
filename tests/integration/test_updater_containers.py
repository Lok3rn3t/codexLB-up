"""Opt-in test for a disposable Linux Docker runner. No application or account is started."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

import pytest

from app.updater.containers import ContainerConfig, Containers

pytestmark = [
    pytest.mark.integration,
    pytest.mark.skipif(
        not sys.platform.startswith("linux") or os.environ.get("CODEX_LB_TEST_DISPOSABLE_DOCKER") != "1",
        reason="requires an explicitly enabled disposable Linux Docker engine",
    ),
]
OLD = "ghcr.io/lok3rn3t/codexlb-up@sha256:0056cac67a38c4e4aff20c1016ab3d4be877f9cdc5c4668fba926e379c1b27a4"
NEW = "ghcr.io/lok3rn3t/codexlb-up@sha256:3ccf02bc911f5cefed2d3249ea49e9a2467c5ca730bc1c44b40e4870c99e44f3"


def _docker(*args: str) -> str:
    return subprocess.check_output(
        ["docker", "--host", "unix:///var/run/docker.sock", *args],
        timeout=300,
        text=True,
        env={"PATH": os.environ["PATH"], "COMPOSE_REMOVE_ORPHANS": "false"},
    ).strip()


def test_nginx_gate_isolates_public_traffic(tmp_path: Path) -> None:
    # Build only from these public files. No host directories, credentials or
    # network interfaces are available to the test container at runtime.
    root = Path(__file__).resolve().parents[2]
    for name in ("gate.py", "nginx.conf"):
        shutil.copyfile(root / "docs/examples/updater" / name, tmp_path / name)
    shutil.copyfile(root / "tests/fixtures/updater/check-nginx.sh", tmp_path / "check-nginx.sh")
    (tmp_path / "Dockerfile").write_text(
        f"FROM {NEW}\n"
        "USER root\n"
        "RUN apt-get update --error-on=any && DEBIAN_FRONTEND=noninteractive "
        "apt-get install -y --no-install-recommends nginx openssl curl\n"
        "WORKDIR /check\n"
        "COPY gate.py nginx.conf check-nginx.sh ./\n"
    )
    tag = f"localhost/updater-gate:{uuid.uuid4().hex}"
    _docker("build", "-t", tag, str(tmp_path))
    try:
        _docker("run", "--rm", "--network=none", "--security-opt=no-new-privileges", tag, "sh", "check-nginx.sh")
    finally:
        _docker("image", "rm", tag)


@pytest.mark.parametrize("kind", ["docker", "compose", "portainer"])
def test_reversible_container_replacement(kind: str, tmp_path: Path) -> None:
    name = f"lb-test-{uuid.uuid4().hex}"
    owner = "io.codexlb.updater.test"
    target = "/var/lib/codex-lb"
    data = tmp_path / "empty"
    data.mkdir()
    data.chmod(0o755)
    mount = f"{data}:{target}"
    sentinel = data / "fixture"
    sentinel.write_text(name)
    sentinel.chmod(0o644)
    # Override the published entry point and command. No listeners, database, or outbound network.
    # PID 1 needs an explicit handler to stop promptly on SIGTERM.
    command = [
        "-c",
        "import signal, sys, time; signal.signal(signal.SIGTERM, lambda *_: sys.exit(0)); time.sleep(900)",
    ]
    if kind == "docker":
        config = ContainerConfig(driver="docker", container=name)
        launch = [
            "run",
            "--detach",
            "--name",
            name,
            "--network",
            "none",
            "--label",
            f"{owner}={name}",
            "--restart",
            "unless-stopped",
            "--volume",
            mount,
            "--env",
            "PROBE=unchanged",
            "--entrypoint",
            "python",
            OLD,
            *command,
        ]
    else:
        path = tmp_path / "compose.json"
        service = {
            "image": OLD,
            "container_name": name,
            "network_mode": "none",
            "labels": {owner: name},
            "restart": "unless-stopped",
            "volumes": [mount],
            "environment": {"PROBE": "unchanged"},
            "entrypoint": ["python"],
            "command": command,
        }
        path.write_text(json.dumps({"services": {"server": service}}), encoding="utf-8")
        config = ContainerConfig.model_validate({"driver": kind, "compose_file": path, "project": name})
        launch = ["compose", "--project-name", name, "--file", str(path), "up", "--detach", "server"]
    driver = Containers(config)
    old, new, safety = (tmp_path / key for key in ("previous", "candidate", "safety"))
    try:
        _docker("image", "pull", OLD)
        _docker(*launch)
        driver.stage("1.27.6", NEW, new)
        driver.capture(old)
        driver.ensure_available(new)
        driver.ensure_available(old)
        assert driver.captured_version(new) == "1.27.6"
        assert driver.captured_version(old) == "1.27.5"
        leases = []
        for point, reference in ((new, NEW), (old, OLD), (safety, NEW), (old, OLD)):
            driver.stop()
            driver.activate(point)
            current = json.loads(_docker("container", "inspect", name))[0]
            assert current["State"]["Running"] and current["Config"]["Image"] == reference
            assert current["Config"]["Labels"][owner] == name and "PROBE=unchanged" in current["Config"]["Env"]
            assert current["HostConfig"]["RestartPolicy"]["Name"] == "unless-stopped"
            assert current["HostConfig"]["NetworkMode"] == "none"
            assert any(m["Destination"] == target and m["Source"] == str(data) for m in current["Mounts"])
            assert _docker("container", "exec", name, "cat", f"{target}/fixture") == name
            if point == new:
                driver.capture(safety)
                assert driver.captured_version(safety) == "1.27.6"
        for point in (old, safety):
            lease = json.loads((point / "container.json").read_bytes())["lease"]
            tag = "localhost/codex-lb-updater:keep-" + lease
            assert _docker("image", "ls", "-q", "--filter", "reference=" + tag)
            leases.append(tag)
            driver.discard(point)
        assert len(set(leases)) == 2
        assert all(not _docker("image", "ls", "-q", "--filter", "reference=" + tag) for tag in leases)
        assert sentinel.read_text() == name
        assert json.loads(_docker("container", "inspect", name))[0]["State"]["Running"]
    finally:
        for identity in _docker("container", "ls", "-aq", "--no-trunc", "--filter", f"label={owner}={name}").split():
            _docker("container", "stop", "--time", "5", identity)
            _docker("container", "rm", identity)
        for point in (old, new, safety):
            driver.discard(point)
