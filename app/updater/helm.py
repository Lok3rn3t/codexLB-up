"""Manage a fixed Helm release with one StatefulSet and an external database."""

from __future__ import annotations

import json
import os
import re
import subprocess
import time
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.updater import artifacts, releases
from app.updater.commands import host_environment

_DNS = r"^[a-z0-9](?:[a-z0-9-]*[a-z0-9])?$"
_IMAGE = f"ghcr.io/{artifacts.REPOSITORY.lower()}"
_PIN = rf"^{re.escape(_IMAGE)}@sha256:[0-9a-f]{{64}}$"
_INSTANCE = "app.kubernetes.io/instance"
_VERSION = "app.kubernetes.io/version"
_FILE = "helm.json"
_TIMEOUT = 900


class HelmConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    driver: Literal["helm"]
    kubeconfig: Path
    context: str = Field(pattern=r"^[a-zA-Z0-9][a-zA-Z0-9_.:@/-]*$", max_length=253)
    namespace: str = Field(pattern=_DNS, max_length=63)
    release: str = Field(pattern=_DNS, max_length=53)
    workload: str = Field(pattern=_DNS, max_length=52)

    @field_validator("kubeconfig")
    @classmethod
    def _absolute(cls, path: Path) -> Path:
        if not path.is_absolute() or path == path.parent or ".." in path.parts:
            raise ValueError("Helm requires an absolute kubeconfig path")
        return path


class _Point(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, hide_input_in_errors=True)

    binding: str = ""
    uid: str = Field(min_length=1)
    version: str
    image: str = Field(pattern=_PIN)
    checksum: str
    replicas: int = Field(ge=1)
    restore: bool
    values: dict[str, Any] = Field(repr=False)

    def chart(self, directory: Path) -> Path:
        return directory / f"codex-lb-{releases.canonical_version(self.version)}.tgz"

    def fingerprint(self, config: HelmConfig) -> str:
        content = self.model_dump_json(exclude={"binding"})
        return artifacts.digest((config.model_dump_json() + "\n" + content).encode())


def _check(condition: object) -> None:
    if not condition:
        raise RuntimeError("Helm release, workload or recovery point does not match the managed installation")


def _private(directory: Path) -> None:
    _check(
        directory.is_absolute() and directory.is_dir() and not directory.is_symlink() and not directory.is_junction()
    )
    if os.name == "posix":
        info = directory.stat()
        _check(info.st_uid == os.geteuid() and not info.st_mode & 0o077)


def _read(path: Path) -> bytes:
    info = path.lstat()
    _check(path.is_file() and not path.is_symlink() and info.st_nlink == 1 and info.st_size <= 4 * 1024 * 1024)
    return path.read_bytes()


def _container(workload: dict[str, Any]) -> dict[str, Any]:
    containers = workload["spec"]["template"]["spec"]["containers"]
    _check(len(containers) == 1)
    return containers[0]


def _database(container: dict[str, Any]) -> dict[str, str]:
    refs = [entry for entry in container["env"] if entry["name"] == "CODEX_LB_DATABASE_URL"]
    _check(len(refs) == 1 and not any(e["name"] == "CODEX_LB_DATABASE_MIGRATE_ON_STARTUP" for e in container["env"]))
    return refs[0]["valueFrom"]["secretKeyRef"]


def _ready(workload: dict[str, Any]) -> None:
    status = workload["status"]
    _check(
        status.get("observedGeneration", 0) >= workload["metadata"]["generation"]
        and status.get("currentRevision") == status.get("updateRevision")
        and status["replicas"] == workload["spec"]["replicas"] > 0
        and status.get("updatedReplicas") == status.get("readyReplicas") == status["replicas"]
    )


class Helm:
    def __init__(self, config: HelmConfig) -> None:
        self.config = config
        self._uid: str | None = None

    def _run(self, tool: Literal["helm", "kubectl"], *args: str, values: dict[str, Any] | None = None) -> bytes:
        cfg = self.config
        context = "--kube-context" if tool == "helm" else "--context"
        env = host_environment()
        env["HELM_NO_PLUGINS"] = "1"
        try:
            return subprocess.run(
                [tool, "--kubeconfig", str(cfg.kubeconfig), context, cfg.context, "--namespace", cfg.namespace, *args],
                input=json.dumps(values).encode() if values else b"",
                env=env,
                capture_output=True,
                check=True,
                timeout=_TIMEOUT * 2 + 60 if args[0] == "upgrade" else 60,
            ).stdout
        except (OSError, subprocess.SubprocessError):
            raise RuntimeError(f"{tool} {args[0]} failed for the configured release") from None

    def _get(self, *args: str) -> dict[str, Any]:
        return artifacts.record(artifacts.decode(self._run("kubectl", "get", *args, "-o", "json")))

    def _status(self, *, allow_failed: bool = False) -> dict[str, Any]:
        cfg = self.config
        status = artifacts.record(artifacts.decode(self._run("helm", "status", cfg.release, "-o", "json")))
        _check(status["name"] == cfg.release and status["namespace"] == cfg.namespace)
        state = artifacts.record(status["info"])["status"]
        _check(state == "deployed" or (allow_failed and state == "failed"))
        return status

    def _live(self) -> dict[str, Any]:
        cfg = self.config
        workload = self._get("statefulset", cfg.workload)
        meta = workload["metadata"]
        labels, owner = meta["labels"], meta["annotations"]
        _check(
            workload["kind"] == "StatefulSet"
            and not workload["spec"].get("volumeClaimTemplates")
            and meta["name"] == cfg.workload
            and meta["namespace"] == cfg.namespace
            and not meta.get("deletionTimestamp")
            and owner["meta.helm.sh/release-name"] == labels[_INSTANCE] == cfg.release
            and owner["meta.helm.sh/release-namespace"] == cfg.namespace
            and labels["app.kubernetes.io/managed-by"] == "Helm"
            and labels["helm.sh/chart"] == "codex-lb-" + releases.canonical_version(labels[_VERSION])
            and workload["spec"]["selector"]["matchLabels"][_INSTANCE] == cfg.release
            and _container(workload)["name"] == "codex-lb"
            and re.fullmatch(_PIN, _container(workload)["image"])
            and meta["uid"]
            and self._uid in (None, meta["uid"])
        )
        for hpa in self._get("hpa")["items"]:
            target = hpa["spec"]["scaleTargetRef"]
            if target["kind"] == "StatefulSet" and target["name"] == cfg.workload:
                raise RuntimeError("Suspend autoscaling and remove the workload HPA before updating")
        self._uid = meta["uid"]
        return workload

    def _render(self, point: _Point, directory: Path) -> str:
        """Preflight both images and reject any additional upgrade hooks."""
        try:
            import yaml
        except ImportError:
            raise RuntimeError("Install codexLB-up[updater] on the Helm operator host") from None
        raw = self._run(
            "helm",
            "template",
            self.config.release,
            str(point.chart(directory)),
            "--is-upgrade",
            "--skip-tests",
            "--kube-version",
            "1.32.0",
            "--values",
            "-",
            values=point.values,
        )
        try:
            resources = [r for r in yaml.safe_load_all(raw) if r]
        except yaml.YAMLError:
            raise RuntimeError("Invalid Helm chart output") from None
        hooks = [r for r in resources if "helm.sh/hook" in r["metadata"].get("annotations", {})]
        workloads = [r for r in resources if r["kind"] == "StatefulSet"]
        _check(len(hooks) == len(workloads) == sum(r["kind"] == "Job" for r in resources) == 1)
        job, workload = hooks[0], workloads[0]
        gates = workload["spec"]["template"]["spec"].get("initContainers", [])
        _check(
            job["kind"] == "Job"
            and re.fullmatch(r"[a-z0-9][a-z0-9-]{0,54}-migrate", job["metadata"]["name"])
            and job["metadata"]["annotations"]["helm.sh/hook"] in ("pre-upgrade", "pre-install,pre-upgrade")
            and 0 < job["spec"]["activeDeadlineSeconds"] < _TIMEOUT
            and _container(job)["command"] == ["python", "-m", "app.db.migrate", "upgrade"]
            and len(gates) == 1
            and gates[0]["command"][:4] == ["python", "-m", "app.db.migrate", "wait-for-head"]
            and gates[0]["image"] == _container(job)["image"] == _container(workload)["image"] == point.image
            and _database(gates[0]) == _database(_container(job)) == _database(_container(workload))
            and workload["metadata"]["name"] == self.config.workload
            and not workload["spec"].get("volumeClaimTemplates")
            and workload["spec"].get("updateStrategy", {}).get("rollingUpdate", {}).get("partition", 0) == 0
            and _container(workload)["name"] == "codex-lb"
            and workload["spec"]["replicas"] == point.replicas
            and all(r["kind"] not in ("HorizontalPodAutoscaler", "Deployment", "CronJob") for r in resources)
        )
        for item in (job, workload):
            meta = item["metadata"]
            _check(
                meta["namespace"] == self.config.namespace
                and meta["labels"][_INSTANCE] == self.config.release
                and meta["labels"][_VERSION] == point.version
                and item["spec"]["template"]["metadata"]["labels"][_INSTANCE] == self.config.release
            )
        return job["metadata"]["name"]

    def _save(self, version: str, image: str, directory: Path, *, restore: bool) -> None:
        workload = self._live()
        _ready(workload)
        values = artifacts.record(self._status()["config"])
        _check(
            artifacts.record(values.get("postgresql", {})).get("enabled") is False
            and artifacts.record(values.get("auth", {})).get("existingSecret")
            and all(
                artifacts.record(values.get(k, {})).get("enabled", False) is False
                for k in ("autoscaling", "dbInit", "externalSecrets")
            )
            and artifacts.record(values.get("config", {})).get("databaseMigrateOnStartup", False) is False
            and artifacts.record(values.get("migration", {})).get("enabled", True) is True
        )
        if restore:
            _check(_container(workload)["image"] == image and workload["metadata"]["labels"][_VERSION] == version)
        values["image"] = {
            **artifacts.record(values.get("image", {})),
            "registry": "ghcr.io",
            "repository": artifacts.REPOSITORY.lower(),
            "tag": version,
            "digest": image.split("@")[-1],
        }
        _private(directory)
        chart = directory / f"codex-lb-{releases.canonical_version(version)}.tgz"
        point = _Point(
            uid=workload["metadata"]["uid"],
            version=version,
            image=image,
            checksum=artifacts.digest(_read(chart)),
            replicas=workload["spec"]["replicas"],
            restore=restore,
            values=values,
        )
        point.binding = point.fingerprint(self.config)
        self._render(point, directory)
        fd = os.open(directory / _FILE, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        with os.fdopen(fd, "wb") as output:
            output.write(point.model_dump_json().encode())

    def stage(self, version: str, artifact: str, directory: Path) -> None:
        self._save(version, artifact, directory, restore=False)

    def capture(self, directory: Path) -> None:
        # Keep the exact original package locally, independent of Helm history pruning.
        version = releases.canonical_version(self._live()["metadata"]["labels"][_VERSION])
        image = releases.prepare(version, "helm", directory)
        self._save(version, image, directory, restore=True)

    def _load(self, directory: Path) -> _Point:
        _private(directory)
        point = _Point.model_validate_json(_read(directory / _FILE))
        _check(point.binding == point.fingerprint(self.config))
        _check(artifacts.digest(_read(point.chart(directory))) == point.checksum)
        return point

    def captured_version(self, directory: Path) -> str:
        return self._load(directory).version

    def available(self, directory: Path) -> bool:
        try:
            self._load(directory)
            return True
        except (ValueError, RuntimeError, OSError):
            return False

    def ensure_available(self, directory: Path) -> None:
        point = self._load(directory)
        _check(point.uid == self._live()["metadata"]["uid"])
        self._status(allow_failed=point.restore)
        self._render(point, directory)

    def _quiet(self, workload: dict[str, Any]) -> bool:
        status = workload["status"]
        if (
            workload["spec"]["replicas"] != 0
            or status.get("observedGeneration", 0) < workload["metadata"]["generation"]
            or status["replicas"] != 0
        ):
            return False
        # Migration Jobs can outlive a failed Helm process. An empty Pod list alone is insufficient.
        for item in self._get("jobs,pods", "-l", f"{_INSTANCE}={self.config.release}")["items"]:
            state = item.get("status", {})
            if item["kind"] == "Pod":
                if state.get("phase") not in ("Succeeded", "Failed"):
                    return False
            elif (
                item["kind"] != "Job"
                or state.get("active", 0)
                or not any(
                    c["type"] in ("Complete", "Failed") and c["status"] == "True" for c in state.get("conditions", [])
                )
            ):
                return False
        return True

    def stop(self) -> None:
        self._status(allow_failed=True)
        workload = self._live()
        if workload["spec"]["replicas"]:
            self._run(
                "kubectl",
                "scale",
                "statefulset",
                self.config.workload,
                "--replicas=0",
                "--resource-version",
                workload["metadata"]["resourceVersion"],
            )
        deadline = time.monotonic() + _TIMEOUT
        while not self._quiet(self._live()):
            if time.monotonic() >= deadline:
                raise RuntimeError("Could not confirm all application and migration writers stopped")
            time.sleep(2)
        self._status(allow_failed=True)

    def activate(self, directory: Path) -> None:
        point = self._load(directory)
        job = self._render(point, directory)
        workload = self._live()
        _check(point.uid == workload["metadata"]["uid"] and self._quiet(workload))
        self._status(allow_failed=point.restore)
        if not point.restore:
            # Helm's before-hook-creation policy must never remove an unrelated Job.
            existing = self._run("kubectl", "get", "job", job, "--ignore-not-found", "-o", "json")
            if existing.strip():
                previous = artifacts.record(artifacts.decode(existing))
                meta = artifacts.record(previous["metadata"])
                _check(
                    meta["name"] == job
                    and meta["namespace"] == self.config.namespace
                    and artifacts.record(meta["labels"])[_INSTANCE] == self.config.release
                    and "pre-upgrade" in str(artifacts.record(meta["annotations"])["helm.sh/hook"]).split(",")
                    and _container(previous)["command"] == ["python", "-m", "app.db.migrate", "upgrade"]
                )
        version = self._run("helm", "version", "--template", "{{.Version}}")
        _check(version.startswith((b"v3.", b"v4.")))
        # Client-side merge reconciles replicas after kubectl scale took field ownership.
        # A native automatic rollback could start the old binary on the new schema.
        self._run(
            "helm",
            "upgrade",
            self.config.release,
            str(point.chart(directory)),
            "--reset-values",
            "--values",
            "-",
            "--history-max",
            "0",
            "--wait",
            "--timeout",
            f"{_TIMEOUT}s",
            *(["--server-side=false"] if version.startswith(b"v4.") else []),
            *(["--no-hooks"] if point.restore else []),
            values=point.values,
        )
        self._status()
        active = self._live()
        _ready(active)
        _check(
            active["metadata"]["labels"][_VERSION] == point.version
            and _container(active)["image"] == point.image
            and active["spec"]["replicas"] == point.replicas
        )

    def discard(self, directory: Path) -> None:
        """The updater owns only local files. Helm history, Jobs, Secrets and volumes belong to the operator."""
