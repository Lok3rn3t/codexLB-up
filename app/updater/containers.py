"""Operator-only drivers for one Docker container or one local Compose service."""

from __future__ import annotations

import hashlib
import json
import os
import re
import socket
import subprocess
import uuid
from http.client import HTTPConnection, HTTPException
from pathlib import Path
from typing import Any, Literal, Self

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.updater.artifacts import REPOSITORY, SOURCE
from app.updater.backups import require_unmounted, sync_directory
from app.updater.commands import host_environment
from app.updater.releases import canonical_version

_IMAGE = f"ghcr.io/{REPOSITORY.lower()}"
_ID = r"[0-9a-f]{64}"
_DIGEST = rf"sha256:{_ID}"
_PIN = rf"{re.escape(_IMAGE)}@{_DIGEST}"
_NAME = r"^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,126}$"
_COMPOSE = "com.docker.compose."
_DATA = "/var/lib/codex-lb"
_KEEP = "localhost/codex-lb-updater:keep-"
_FILE = "container.json"


class ContainerConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    driver: Literal["docker", "compose", "portainer"]
    socket_path: str = Field(default="/var/run/docker.sock", pattern=r"^/[a-zA-Z0-9_./-]+$")
    container: str | None = Field(default=None, pattern=_NAME)
    compose_file: Path | None = None
    project: str | None = Field(default=None, pattern=r"^[a-z0-9][a-z0-9_-]{0,126}$")
    service: str = Field(default="server", pattern=_NAME)

    @model_validator(mode="after")
    def _target(self) -> Self:
        if self.driver == "docker":
            if not self.container or self.compose_file or self.project or self.service != "server":
                raise ValueError("Standalone Docker requires only the configured container name")
        elif self.container or not self.project or not self.compose_file or not self.compose_file.is_absolute():
            raise ValueError("A local Compose file and project are required")
        return self


class _Point(BaseModel):
    model_config = ConfigDict(extra="forbid", hide_input_in_errors=True)

    binding: str = Field(pattern=f"^{_ID}$")
    reference: str = Field(pattern=f"^{_PIN}$")
    image_id: str = Field(pattern=f"^{_DIGEST}$")
    lease: str | None = Field(default=None, pattern=r"^[0-9a-f]{32}$")
    # Docker and Compose own this versioned configuration tree. It can contain secrets.
    settings: dict[str, Any] = Field(repr=False)


def _ensure(ok: object) -> None:
    if not ok:
        raise RuntimeError("Docker deployment identity or configuration mismatch")


class _Socket(HTTPConnection):
    """The Engine create API preserves HostConfig without putting secrets on argv."""

    def __init__(self, path: str) -> None:
        super().__init__("localhost", timeout=60)
        self.path = path

    def connect(self) -> None:
        if not hasattr(socket, "AF_UNIX"):
            raise RuntimeError("Docker requires a local Unix socket")
        self.sock = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
        self.sock.settimeout(self.timeout)
        self.sock.connect(self.path)


class Containers:
    def __init__(self, config: ContainerConfig) -> None:
        self.config = config
        self._binding = hashlib.sha256(config.model_dump_json().encode()).hexdigest()
        self._bound: str | None = None

    def _docker(self, *args: str, data: bytes | None = None) -> bytes:
        # Ignore inherited contexts and Compose auto-removal settings. Never log engine output.
        env = host_environment()
        env["COMPOSE_REMOVE_ORPHANS"] = "false"
        try:
            result = subprocess.run(
                ["docker", "--host", f"unix://{self.config.socket_path}", *args],
                input=data or b"",
                capture_output=True,
                env=env,
                timeout=300,
                check=True,
            )
        except (OSError, subprocess.SubprocessError):
            raise RuntimeError("Local Docker operation failed") from None
        return result.stdout

    def _inspect(self, resource: str, target: str) -> dict[str, Any]:
        records = json.loads(self._docker(resource, "inspect", target))
        _ensure(isinstance(records, list) and len(records) == 1 and isinstance(records[0], dict))
        return records[0]

    def _image(self, target: str) -> dict[str, Any]:
        image = self._inspect("image", target)
        labels = image["Config"].get("Labels") or {}
        _ensure(re.fullmatch(_DIGEST, image["Id"]) and labels.get("org.opencontainers.image.source") == SOURCE)
        _ensure(any(re.fullmatch(_PIN, ref) for ref in image.get("RepoDigests") or []))
        canonical_version(labels.get("org.opencontainers.image.version", ""))
        return image

    def _current(self) -> dict[str, Any] | None:
        config = self.config
        if config.container:
            filters = [f"name=^/{re.escape(config.container)}$"]
        else:
            filters = [f"label={_COMPOSE}project={config.project}", f"label={_COMPOSE}service={config.service}"]
        matches = self._docker(
            "container", "ls", "--all", "--quiet", "--no-trunc", *(arg for f in filters for arg in ("--filter", f))
        ).split()
        if not matches:
            _ensure(self._bound is None)
            return None
        _ensure(len(matches) == 1)
        identity = matches[0].decode("ascii")
        _ensure(re.fullmatch(_ID, identity) and self._bound in (None, identity))
        current = self._inspect("container", identity)
        _ensure(current["Id"] == identity and re.fullmatch(_DIGEST, current["Image"]))
        labels = current["Config"].get("Labels") or {}
        _ensure(not labels.get("com.docker.swarm.service.id") and not current["HostConfig"].get("AutoRemove"))
        if config.container:
            _ensure(current["Name"] == "/" + config.container and _COMPOSE + "project" not in labels)
        else:
            _ensure(
                labels.get(_COMPOSE + "project") == config.project
                and labels.get(_COMPOSE + "service") == config.service
                and labels.get(_COMPOSE + "oneoff") == "False"
            )
        self._image(current["Image"])
        return current

    def _compose(self, *args: str, model: dict[str, Any] | None = None) -> bytes:
        cfg = self.config
        if cfg.compose_file is None or not cfg.project:
            raise RuntimeError("Missing local Compose target")
        return self._docker(
            "compose",
            "--project-name",
            cfg.project,
            "--project-directory",
            str(cfg.compose_file.parent),
            "--file",
            str(cfg.compose_file) if model is None else "-",
            *args,
            data=json.dumps(model).encode() if model is not None else None,
        )

    def _stack(self, current: dict[str, Any]) -> dict[str, Any]:
        # Store the resolved project privately. Compose escapes literal dollar signs in config JSON.
        model = json.loads(self._compose("config", "--format", "json"))
        name = self.config.service
        service = model["services"][name]
        _ensure(
            model["name"] == self.config.project
            and not service.get("build")
            and service.get("scale", 1) == 1
            and service.get("deploy", {}).get("replicas", 1) == 1
        )
        _ensure(service["image"].startswith((_IMAGE + ":", _IMAGE + "@")))
        service["image"] = current["Config"]["Image"]
        # Refuse local edits that would silently change settings during the upgrade.
        expected = current["Config"]["Labels"][_COMPOSE + "config-hash"]
        actual = self._compose("config", "--hash", name, model=model).decode().split()
        _ensure(actual == [name, expected])
        return model

    @staticmethod
    def _standalone(current: dict[str, Any], image: dict[str, Any]) -> dict[str, Any]:
        config, host = current["Config"].copy(), current["HostConfig"]
        _ensure(not host.get("Privileged") and not host.get("VolumesFrom") and not host.get("PublishAllPorts"))
        for bindings in (host.get("PortBindings") or {}).values():
            _ensure(all(binding.get("HostPort") not in (None, "", "0") for binding in bindings or []))
        _ensure(not host["NetworkMode"].startswith("container:"))
        for mount in current["Mounts"]:
            if mount["Type"] == "volume":
                name, target = mount["Name"], mount["Destination"]
                _ensure(
                    any(bind.split(":")[:2] == [name, target] for bind in host.get("Binds") or [])
                    or any(m.get("Source") == name and m["Target"] == target for m in host.get("Mounts") or [])
                )
        # Keep operator overrides while letting the new image supply its own defaults.
        base = image["Config"]
        for key in ("Cmd", "Entrypoint", "User", "WorkingDir", "Healthcheck", "StopSignal"):
            if config.get(key) == base.get(key):
                config.pop(key, None)
        config.pop("Image")
        if config.get("Hostname") == current["Id"][:12]:
            config.pop("Hostname")
        config["Env"] = [v for v in config.get("Env") or [] if v not in (base.get("Env") or [])]
        config["Labels"] = {
            k: v for k, v in (config.get("Labels") or {}).items() if (base.get("Labels") or {}).get(k) != v
        }
        endpoints = {}
        for name, network in current["NetworkSettings"]["Networks"].items():
            endpoints[name] = {
                k: network[k] for k in ("IPAMConfig", "Links", "Aliases", "DriverOpts", "GwPriority") if network.get(k)
            }
        return {**config, "HostConfig": host, "NetworkingConfig": {"EndpointsConfig": endpoints}}

    def _save(self, directory: Path, point: _Point) -> None:
        directory.mkdir(mode=0o700, exist_ok=True)
        require_unmounted(directory)
        _ensure(not directory.is_symlink() and not directory.is_junction() and not any(directory.iterdir()))
        if os.name == "posix":
            _ensure(directory.stat().st_uid == os.geteuid() and not directory.stat().st_mode & 0o077)
        fd = os.open(directory / _FILE, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as output:
            output.write(point.model_dump_json())
            output.flush()
            os.fsync(output.fileno())
        sync_directory(directory)
        sync_directory(directory.parent)

    def _load(self, directory: Path) -> _Point:
        path = directory / _FILE
        require_unmounted(directory)
        _ensure(not directory.is_symlink() and not directory.is_junction() and not path.is_symlink() and path.is_file())
        _ensure(path.stat().st_nlink == 1)
        if os.name == "posix":
            for entry in (directory, path):
                _ensure(entry.stat().st_uid == os.geteuid() and not entry.stat().st_mode & 0o077)
        point = _Point.model_validate_json(path.read_bytes())
        _ensure(point.binding == self._binding)
        if self.config.container:
            host = point.settings.get("HostConfig")
            _ensure(
                isinstance(host, dict)
                and isinstance(host.get("NetworkMode"), str)
                and not host["NetworkMode"].startswith("container:")
                and not any(host.get(k) for k in ("Privileged", "VolumesFrom", "PublishAllPorts", "AutoRemove"))
            )
        else:
            services = point.settings.get("services")
            _ensure(
                point.settings.get("name") == self.config.project
                and isinstance(services, dict)
                and isinstance(services.get(self.config.service), dict)
                and not services[self.config.service].get("build")
            )
        return point

    def available(self, directory: Path) -> bool:
        try:
            self._load(directory)
        except (OSError, ValueError, RuntimeError):
            return False
        return True

    def captured_version(self, directory: Path) -> str:
        point = self._load(directory)
        image = self._image(point.reference)
        _ensure(image["Id"] == point.image_id)
        return canonical_version(image["Config"]["Labels"]["org.opencontainers.image.version"])

    def _ready(self, directory: Path) -> _Point:
        point = self._load(directory)
        _ensure(self._image(point.reference)["Id"] == point.image_id)
        if point.lease:
            _ensure(self._inspect("image", _KEEP + point.lease)["Id"] == point.image_id)
        if not self.config.container:
            self._compose("config", "--quiet", model=point.settings)
        return point

    def ensure_available(self, directory: Path) -> None:
        self._ready(directory)

    def _snapshot(self, directory: Path, ref: str, image_id: str, lease: str | None) -> None:
        current = self._current()
        if current is None or not current["State"]["Running"]:
            raise RuntimeError("Expected one running Docker deployment")
        self._bound = current["Id"]
        _ensure(
            any(m["Destination"] == _DATA and m["Type"] in ("bind", "volume") and m["RW"] for m in current["Mounts"])
        )
        settings = (
            self._standalone(current, self._image(current["Image"])) if self.config.container else self._stack(current)
        )
        point = _Point(binding=self._binding, reference=ref, image_id=image_id, settings=settings, lease=lease)
        self._save(directory, point)

    def stage(self, version: str, artifact: str, directory: Path) -> None:
        _ensure(re.fullmatch(_PIN, artifact))
        self._docker("image", "pull", artifact)
        image = self._image(artifact)
        _ensure(image["Config"]["Labels"]["org.opencontainers.image.version"] == canonical_version(version))
        self._snapshot(directory, artifact, image["Id"], None)

    def capture(self, directory: Path) -> None:
        current = self._current()
        if current is None:
            raise RuntimeError("Docker deployment missing")
        self._bound = current["Id"]
        image = self._image(current["Image"])
        refs = [ref for ref in image["RepoDigests"] if re.fullmatch(_PIN, ref)]
        _ensure(refs and self._image(refs[0])["Id"] == image["Id"])
        lease = uuid.uuid4().hex
        tag = _KEEP + lease
        _ensure(not self._tag_ids(tag))
        self._snapshot(directory, refs[0], image["Id"], lease)
        self._docker("image", "tag", image["Id"], tag)
        _ensure(self._inspect("image", tag)["Id"] == image["Id"])

    def _tag_ids(self, tag: str) -> list[bytes]:
        return self._docker("image", "ls", "--quiet", "--no-trunc", "--filter", "reference=" + tag).split()

    def stop(self) -> None:
        current = self._current()
        if current is not None:
            self._bound = current["Id"]
            if current["State"]["Running"]:
                self._docker("container", "stop", "--time", "60", self._bound)
                current = self._current()
            _ensure(current and not current["State"]["Running"] and current["State"]["Status"] in ("created", "exited"))

    def _create(self, point: _Point) -> None:
        connection = _Socket(self.config.socket_path)
        try:
            body = json.dumps({**point.settings, "Image": point.reference}).encode()
            connection.request(
                "POST",
                f"/v1.44/containers/create?name={self.config.container}",
                body,
                {"Content-Type": "application/json"},
            )
            with connection.getresponse() as response:
                _ensure(response.status == 201)
                identity = json.loads(response.read(65536))["Id"]
                _ensure(re.fullmatch(_ID, identity))
        except (OSError, HTTPException, ValueError, KeyError):
            raise RuntimeError("Failed to create the configured Docker container") from None
        finally:
            connection.close()
        self._bound = identity
        created = self._current()
        _ensure(created and created["Image"] == point.image_id)
        self._docker("container", "start", identity)

    def activate(self, directory: Path) -> None:
        point = self._ready(directory)
        current = self._current()
        _ensure(current is None or current["State"]["Status"] in ("created", "exited"))
        self._bound = None
        if self.config.container:
            if current is not None:
                self._docker("container", "rm", current["Id"])
            self._create(point)
        else:
            service = self.config.service
            point.settings["services"][service]["image"] = point.reference
            self._compose(
                "up",
                "--detach",
                "--no-build",
                "--no-deps",
                "--pull",
                "never",
                "--force-recreate",
                service,
                model=point.settings,
            )
        active = self._current()
        if active is None or active["Image"] != point.image_id or not active["State"]["Running"]:
            raise RuntimeError("Configured Docker deployment did not start the requested image")
        self._bound = active["Id"]

    def discard(self, directory: Path) -> None:
        if not (directory / _FILE).exists():
            return
        point = self._load(directory)
        if point.lease:
            tag = _KEEP + point.lease
            ids = self._tag_ids(tag)
            if ids:
                _ensure(ids == [point.image_id.encode()] and self._inspect("image", tag)["Id"] == point.image_id)
                # Release only this reference. Docker owns layer retention and shared cache accounting.
                self._docker("image", "rm", "--no-prune", tag)
                _ensure(not self._tag_ids(tag))
