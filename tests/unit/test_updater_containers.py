from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest
from pydantic import ValidationError

from app.updater import backups, containers
from app.updater.containers import ContainerConfig, Containers

pytestmark = pytest.mark.unit
REPO = "ghcr.io/lok3rn3t/codexlb-up"
OLD = REPO + "@sha256:" + "a" * 64
NEW = REPO + "@sha256:" + "b" * 64
DATA = "/var/lib/codex-lb"
SECRET = "EXAMPLE=kept-private"
PREFIX = "com.docker.compose."


def _json(value: object) -> bytes:
    return json.dumps(value).encode()


class Engine:
    def __init__(self, compose: bool) -> None:
        self.compose = compose
        self.ref: str | None = OLD
        self.running = True
        self.identity = "f" * 64
        self.tags: dict[str, str] = {}
        self.commands: list[tuple[str, ...]] = []
        self.host = {
            "Binds": [f"store:{DATA}"],
            "NetworkMode": "app",
            "RestartPolicy": {"Name": "unless-stopped"},
            "PortBindings": {"2455/tcp": [{"HostIp": "127.0.0.1", "HostPort": "8245"}]},
        }
        self.labels = (
            {
                PREFIX + "project": "demo",
                PREFIX + "service": "server",
                PREFIX + "oneoff": "False",
                PREFIX + "config-hash": "matching",
            }
            if compose
            else {}
        )
        self.source = "https://github.com/Lok3rn3t/codexLB-up"
        self.multiple = False
        self.fail: str | None = None

    def image(self, ref: str) -> dict[str, Any]:
        assert ref in (OLD, NEW, "sha256:" + "1" * 64, "sha256:" + "2" * 64)
        old = ref in (OLD, "sha256:" + "1" * 64)
        labels = {
            "org.opencontainers.image.source": self.source,
            "org.opencontainers.image.version": "1.2.2" if old else "1.2.3",
        }
        return {
            "Id": "sha256:" + ("1" if old else "2") * 64,
            "RepoDigests": [OLD if old else NEW],
            "Config": {"Labels": labels, "Cmd": ["default"], "Env": ["INHERITED=default"]},
        }

    def current(self) -> dict[str, Any]:
        assert self.ref
        image = self.image(self.ref)
        return {
            "Name": "/demo",
            "Id": self.identity,
            "Image": image["Id"],
            "HostConfig": self.host,
            "Config": {
                "Labels": {**image["Config"]["Labels"], **self.labels},
                "Image": self.ref,
                "Hostname": self.identity[:12],
                "Env": [SECRET, "INHERITED=default"],
                "Cmd": ["default"],
            },
            "State": {"Running": self.running, "Status": "running" if self.running else "exited"},
            "NetworkSettings": {"Networks": {"app": {"Aliases": ["frontend"], "IPAddress": "10.0.2.1"}}},
            "Mounts": [{"Name": "store", "Type": "volume", "Destination": DATA, "RW": True}],
        }

    def _install(self, ref: str) -> None:
        assert ref in (OLD, NEW)
        self.ref = ref
        self.identity = "b" * 64 if ref == NEW else "a" * 64

    def socket(self, path: str) -> MagicMock:
        assert path == "/var/run/docker.sock"
        conn = MagicMock()
        response = conn.getresponse.return_value.__enter__.return_value

        def create(method: str, url: str, data: bytes, headers: dict[str, str]) -> None:
            assert method == "POST" and url.endswith("/containers/create?name=demo") and self.ref is None
            config = json.loads(data)
            assert config["HostConfig"] == self.host
            assert config["NetworkingConfig"] == {"EndpointsConfig": {"app": {"Aliases": ["frontend"]}}}
            assert config["Env"] == [SECRET] and not config["Labels"] and "Cmd" not in config
            if self.fail == "create":
                response.status = 500
                return
            self._install(config["Image"])
            response.status = 201
            response.read.return_value = _json({"Id": self.identity})

        conn.request.side_effect = create
        return conn

    def command(self, *args: str, data: bytes | None = None) -> bytes:
        self.commands.append(args)
        assert SECRET not in " ".join(args)
        if args[0] == "compose":
            assert self.compose and args[1:3] == ("--project-name", "demo")
            if "config" in args:
                if "--hash" in args:
                    return b"server changed" if self.fail == "hash" else b"server matching"
                return _json(
                    {
                        "name": "demo",
                        "services": {"server": {"image": REPO + ":latest", "environment": {"EXAMPLE": "kept-private"}}},
                    }
                )
            assert args[args.index("up") :] == (
                "up",
                "--detach",
                "--no-build",
                "--no-deps",
                "--pull",
                "never",
                "--force-recreate",
                "server",
            )
            assert data and not self.running
            service = json.loads(data)["services"]["server"]
            assert service["environment"]["EXAMPLE"] == "kept-private"
            self._install(service["image"])
            if self.fail == "up":
                raise RuntimeError("Failed to start")
            self.running = True
            return b""
        match args[:2]:
            case "container", "ls":
                return (self.identity.encode() + b"\n") * (2 if self.multiple else 1) if self.ref else b""
            case "container", "inspect":
                assert args[-1] == self.identity
                return _json([self.current()])
            case "container", "stop":
                assert args[-1] == self.identity and self.running
                self.running = self.fail == "stop"
            case "container", "rm":
                assert not self.compose and not self.running and args[2:] == (self.identity,)
                self.ref = None
            case "container", "start":
                assert args[-1] == self.identity
                if self.fail == "start":
                    raise RuntimeError("Failed to start")
                self.running = True
            case "image", "inspect":
                return _json([self.image(self.tags.get(args[-1], args[-1]))])
            case "image", "ls":
                return self.tags.get(args[-1].removeprefix("reference="), "").encode()
            case "image", "tag":
                assert args[3].startswith("localhost/codex-lb-updater:keep-")
                self.tags[args[3]] = args[2]
            case "image", "rm":
                assert args[2] == "--no-prune" and args[3] in self.tags
                del self.tags[args[3]]
            case "image", "pull":
                assert args[-1] == NEW
            case _:
                pytest.fail("Unexpected Docker operation")
        return b""


def _setup(kind: str, root: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Containers, Engine]:
    if kind == "docker":
        config = ContainerConfig(driver="docker", container="demo")
    else:
        config = ContainerConfig.model_validate(
            {"driver": kind, "compose_file": root / "stack.yaml", "project": "demo"}
        )
    engine = Engine(kind != "docker")
    driver = Containers(config)
    monkeypatch.setattr(driver, "_docker", engine.command)
    monkeypatch.setattr(containers, "_Socket", engine.socket)
    return driver, engine


@pytest.mark.parametrize("kind", ["docker", "compose", "portainer"])
def test_repeated_recovery_keeps_settings_and_scopes_cleanup(
    kind: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver, engine = _setup(kind, tmp_path, monkeypatch)
    old, new, safety = (tmp_path / name for name in ("old", "new", "rollback"))
    driver.stage("1.2.3", NEW, new)
    driver.capture(old)
    assert driver.captured_version(old) == "1.2.2"
    assert driver.captured_version(new) == "1.2.3"
    assert driver.available(old) and not driver.available(tmp_path / "absent")
    driver.ensure_available(old)
    original = (old / "container.json").read_bytes()
    if os.name == "posix":
        assert not (old / "container.json").stat().st_mode & 0o077
    driver.stop()
    driver.stop()
    driver.activate(new)
    driver.capture(safety)
    for point, target in ((old, OLD), (safety, NEW), (old, OLD)):
        driver.stop()
        driver.activate(point)
        assert engine.running and engine.ref == target
    assert (old / "container.json").read_bytes() == original
    assert len(engine.tags) == 2
    driver.discard(safety)
    driver.discard(safety)
    driver.discard(new)
    assert list(engine.tags.values()) == [engine.image(OLD)["Id"]]
    assert all("prune" not in command and "volume" not in command for command in engine.commands)
    driver.discard(old)
    assert not engine.tags


@pytest.mark.parametrize(("kind", "error"), [("docker", "create"), ("docker", "start"), ("portainer", "up")])
def test_restore_after_partial_replacement(
    kind: str, error: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver, engine = _setup(kind, tmp_path, monkeypatch)
    driver.stage("1.2.3", NEW, tmp_path / "new")
    driver.capture(tmp_path / "old")
    driver.stop()
    engine.fail = error
    with pytest.raises(RuntimeError):
        driver.activate(tmp_path / "new")
    engine.fail = None
    driver.stop()
    driver.activate(tmp_path / "old")
    assert engine.ref == OLD and engine.running


def test_refuse_mutable_wrong_version_or_foreign_images(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    driver, engine = _setup("docker", tmp_path, monkeypatch)
    for bad in (REPO + ":latest", NEW.replace("lok3rn3t", "unknown"), NEW + " --privileged"):
        with pytest.raises(RuntimeError):
            driver.stage("1.2.3", bad, tmp_path)
    assert not engine.commands
    with pytest.raises(RuntimeError):
        driver.stage("1.2.4", NEW, tmp_path)
    engine.source = "https://github.com/another/repo"
    with pytest.raises(RuntimeError):
        driver.stop()
    assert engine.running and not list(tmp_path.iterdir())


def test_refuse_ambiguous_target_and_compose_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    driver, engine = _setup("compose", tmp_path, monkeypatch)
    engine.multiple = True
    with pytest.raises(RuntimeError):
        driver.stop()
    engine.multiple = False
    engine.fail = "hash"
    with pytest.raises(RuntimeError):
        driver.capture(tmp_path / "old")
    assert engine.running and not engine.tags


def test_stop_rechecks_that_the_bound_container_has_exited(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    driver, engine = _setup("docker", tmp_path, monkeypatch)
    engine.fail = "stop"
    with pytest.raises(RuntimeError):
        driver.stop()
    assert engine.running


@pytest.mark.parametrize("kind", ["docker", "compose"])
def test_invalid_nested_recovery_configuration_is_unavailable(
    kind: str, tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    driver, engine = _setup(kind, tmp_path, monkeypatch)
    point = tmp_path / "old"
    driver.capture(point)
    path = point / "container.json"
    data = json.loads(path.read_bytes())
    data["settings"]["HostConfig" if kind == "docker" else "services"] = "invalid"
    path.write_text(json.dumps(data))
    assert not driver.available(point)
    with pytest.raises(RuntimeError):
        driver.activate(point)
    assert engine.running and len(engine.tags) == 1


def test_wrong_binding_or_reassigned_tag_cannot_remove_data(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    driver, engine = _setup("docker", tmp_path, monkeypatch)
    directory = tmp_path / "old"
    driver.capture(directory)
    unrelated = Containers(ContainerConfig(driver="docker", container="someone-else"))
    monkeypatch.setattr(unrelated, "_docker", engine.command)
    with pytest.raises(RuntimeError):
        unrelated.discard(directory)
    engine.tags[next(iter(engine.tags))] = engine.image(NEW)["Id"]
    assert driver.available(directory)
    with pytest.raises(RuntimeError):
        driver.ensure_available(directory)
    with pytest.raises(RuntimeError):
        driver.discard(directory)
    assert len(engine.tags) == 1 and engine.running


def test_docker_metadata_persisted_before_retention_tag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    driver, engine = _setup("docker", tmp_path, monkeypatch)
    old = tmp_path / "old"
    syncs: list[Path] = []
    flush = MagicMock()
    monkeypatch.setattr(containers, "sync_directory", syncs.append)
    monkeypatch.setattr(os, "fsync", flush)
    driver.capture(old)
    flush.assert_called_once()
    assert syncs == [old, tmp_path]
    monkeypatch.setattr(backups, "_mounts", lambda: {old / "container.json"})
    with pytest.raises(RuntimeError):
        driver.discard(old)
    assert engine.running and len(engine.tags) == 1
    flush.side_effect = OSError("disk unavailable")
    with pytest.raises(OSError):
        driver.capture(tmp_path / "failed")
    assert len(engine.tags) == 1


def test_retention_does_not_overwrite_existing_tag(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    driver, engine = _setup("docker", tmp_path, monkeypatch)
    lease = containers.uuid.uuid4()
    tag = "localhost/codex-lb-updater:keep-" + lease.hex
    original = engine.image(NEW)["Id"]
    engine.tags[tag] = original
    monkeypatch.setattr(containers.uuid, "uuid4", lambda: lease)
    with pytest.raises(RuntimeError):
        driver.capture(tmp_path / "old")
    assert engine.tags == {tag: original}
    assert not (tmp_path / "old").exists()


@pytest.mark.parametrize(
    "config",
    [
        {"driver": "docker", "container": "--all"},
        {"driver": "docker", "container": "demo", "command": "run"},
        {"driver": "portainer", "project": "a", "compose_file": "../stack.yml"},
        {"driver": "compose", "project": "a", "service": "server;sh"},
        {"driver": "docker", "container": "demo", "socket_path": "tcp://example.invalid"},
    ],
)
def test_only_explicit_local_configuration(config: dict[str, str]) -> None:
    with pytest.raises(ValidationError):
        ContainerConfig.model_validate(config)


def test_cli_has_no_shell_or_ambient_context_and_suppresses_output(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("DOCKER_CONTEXT", "outside")
    monkeypatch.setenv("COMPOSE_REMOVE_ORPHANS", "true")
    command = MagicMock(side_effect=subprocess.CalledProcessError(1, [SECRET], stderr=SECRET))
    monkeypatch.setattr(subprocess, "run", command)
    with pytest.raises(RuntimeError) as exc:
        Containers(ContainerConfig(driver="docker", container="demo")).stop()
    assert SECRET not in str(exc.value)
    assert command.call_args.args[0][:3] == ["docker", "--host", "unix:///var/run/docker.sock"]
    options = command.call_args.kwargs
    assert not options.get("shell") and "DOCKER_CONTEXT" not in options["env"]
    assert options["env"]["COMPOSE_REMOVE_ORPHANS"] == "false"
