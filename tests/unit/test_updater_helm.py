from __future__ import annotations

import json
import os
import subprocess
from pathlib import Path
from typing import Any
from unittest.mock import Mock

import pytest
from pydantic import ValidationError

from app.updater import helm
from app.updater.helm import Helm, HelmConfig

pytestmark = pytest.mark.unit
OLD, NEW = "1.27.6", "1.27.7-beta.1"
IMAGE = "ghcr.io/lok3rn3t/codexlb-up@sha256:"
PINS = {OLD: IMAGE + "a" * 64, NEW: IMAGE + "b" * 64}
INSTANCE = "app.kubernetes.io/instance"
WORKLOAD = "sample-codex-lb-workload"
SECRET = "synthetic-private-setting"


def _prepare(version: str, driver: str, directory: Path) -> str:
    assert driver == "helm"
    directory.mkdir(mode=0o700)
    (directory / f"codex-lb-{version}.tgz").write_bytes(version.encode())
    return PINS[version]


def _resource(version: str, job: bool = False) -> dict[str, Any]:
    labels = {
        INSTANCE: "sample",
        "app.kubernetes.io/managed-by": "Helm",
        "app.kubernetes.io/version": version,
        "helm.sh/chart": "codex-lb-" + version,
    }
    env = [{"name": "CODEX_LB_DATABASE_URL", "valueFrom": {"secretKeyRef": {"name": "secrets", "key": "db"}}}]
    template = {"image": PINS[version], "env": env}
    migration = ["python", "-m", "app.db.migrate"]
    pod = (
        {"containers": [{**template, "name": "migrate", "command": migration + ["upgrade"]}]}
        if job
        else {
            "containers": [{**template, "name": "codex-lb"}],
            "initContainers": [{**template, "command": migration + ["wait-for-head"]}],
        }
    )
    return {
        "kind": "Job" if job else "StatefulSet",
        "metadata": {
            "name": "sample-codex-lb-migrate" if job else WORKLOAD,
            "uid": "uid-1",
            "namespace": "demo",
            "generation": 7,
            "resourceVersion": "v10",
            "labels": labels,
            "annotations": {"helm.sh/hook": "pre-install,pre-upgrade"}
            if job
            else {
                "meta.helm.sh/release-name": "sample",
                "meta.helm.sh/release-namespace": "demo",
            },
        },
        "spec": {
            "replicas": 2,
            "activeDeadlineSeconds": 300,
            "selector": {"matchLabels": {INSTANCE: "sample"}},
            "template": {"metadata": {"labels": {INSTANCE: "sample"}}, "spec": pod},
        },
        "status": {"observedGeneration": 7, "replicas": 2, "readyReplicas": 2, "updatedReplicas": 2},
    }


class Cluster:
    def __init__(self) -> None:
        self.workload = _resource(OLD)
        self.values: dict[str, Any] = {
            "auth": {"existingSecret": "secrets"},
            "postgresql": {"enabled": False},
            "extraEnv": [{"name": "PRIVATE", "value": SECRET}],
        }
        self.state = "deployed"
        self.hpa: list[dict[str, Any]] = []
        self.items: list[dict[str, Any]] = []
        self.previous_job: dict[str, Any] | None = None
        self.failure = False
        self.corrupt = False
        self.v4 = True
        self.calls: list[tuple[str, ...]] = []
        self.upgrades: list[tuple[str, ...]] = []

    def run(self, tool: str, *args: str, values: dict[str, Any] | None = None) -> bytes:
        assert SECRET not in " ".join(args)
        self.calls.append((tool, *args))
        match tool, args[0]:
            case "kubectl", "get":
                assert args[-2:] == ("-o", "json")
                if args[1] == "statefulset":
                    assert args[2] == WORKLOAD
                    return json.dumps(self.workload).encode()
                if args[1] == "hpa":
                    return json.dumps({"items": self.hpa}).encode()
                if args[1] == "job":
                    return json.dumps(self.previous_job).encode() if self.previous_job else b""
                assert args[1:4] == ("jobs,pods", "-l", INSTANCE + "=sample")
                return json.dumps({"items": self.items}).encode()
            case "kubectl", "scale":
                assert args[1:] == ("statefulset", WORKLOAD, "--replicas=0", "--resource-version", "v10")
                self.workload["spec"]["replicas"] = self.workload["status"]["replicas"] = 0
                return b""
            case "helm", "status":
                return json.dumps(
                    {"name": "sample", "namespace": "demo", "config": self.values, "info": {"status": self.state}}
                ).encode()
            case "helm", "version":
                return b"v4.3.3" if self.v4 else b"v3.20.0"
            case "helm", "template" | "upgrade":
                assert values and values["extraEnv"][0]["value"] == SECRET
                assert args[1] == "sample" and args[args.index("--values") + 1] == "-"
                version = Path(args[2]).read_text()
                assert values["image"]["digest"] == PINS[version].split("@")[1]
                if args[0] == "template":
                    assert "--is-upgrade" in args and "--skip-tests" in args
                    job = _resource(OLD if self.corrupt else version, True)
                    return (json.dumps(_resource(version)) + "\n---\n" + json.dumps(job)).encode()
                assert self.workload["spec"]["replicas"] == 0
                assert "--reset-values" in args and args[args.index("--history-max") + 1] == "0"
                assert not {"--atomic", "--rollback-on-failure", "--install", "--reuse-values"}.intersection(args)
                assert ("--server-side=false" in args) == self.v4
                self.upgrades.append(args)
                self.workload = _resource(version)
                if self.failure:
                    self.state = "failed"
                    raise RuntimeError("Injected rollout failure")
                self.values, self.state = values, "deployed"
                return b""
            case _:
                pytest.fail(f"Unexpected invocation {tool} {args[0]}")


@pytest.fixture
def managed(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Helm, Cluster]:
    cfg = HelmConfig(
        driver="helm",
        release="sample",
        namespace="demo",
        context="test",
        workload=WORKLOAD,
        kubeconfig=tmp_path / "config",
    )
    driver, cluster = Helm(cfg), Cluster()
    monkeypatch.setattr(driver, "_run", cluster.run)
    monkeypatch.setattr(helm.releases, "prepare", _prepare)
    return driver, cluster


def _stage(driver: Helm, directory: Path) -> None:
    driver.stage(NEW, _prepare(NEW, "helm", directory), directory)


@pytest.mark.parametrize("fail", [False, True])
def test_helm_update_and_repeated_restore_without_history(
    managed: tuple[Helm, Cluster], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, fail: bool
) -> None:
    driver, cluster = managed
    cluster.v4 = fail
    source, target = tmp_path / "original", tmp_path / "new"
    _stage(driver, target)
    driver.capture(source)
    if os.name == "posix":
        assert (source / "helm.json").stat().st_mode & 0o077 == 0
    cluster.calls.clear()
    assert driver.available(source) and driver.available(target) and not cluster.calls
    driver.ensure_available(source)
    monkeypatch.setattr(helm.releases, "prepare", Mock(side_effect=AssertionError("Network restore")))
    with pytest.raises(RuntimeError):
        driver.activate(target)
    driver.stop()
    driver.stop()
    assert sum(c[:2] == ("kubectl", "scale") for c in cluster.calls) == 1
    cluster.previous_job = _resource(OLD, True)
    cluster.failure = fail
    if fail:
        with pytest.raises(RuntimeError, match="rollout failure"):
            driver.activate(target)
        cluster.failure = False
    else:
        driver.activate(target)
    assert "--no-hooks" not in cluster.upgrades[0]
    for _ in range(2):
        driver.stop()
        driver.activate(source)
        assert "--no-hooks" in cluster.upgrades[-1]
        assert cluster.workload == _resource(OLD)
    cluster.calls.clear()
    driver.discard(source)
    assert not cluster.calls


@pytest.mark.parametrize(
    "state",
    [
        {"kind": "Job", "status": {"active": 1}},
        {"kind": "Job", "status": {}},
        {"kind": "Pod", "status": {"phase": "Running"}},
        {"kind": "Pod", "status": {"phase": "Unknown"}},
    ],
)
def test_helm_waits_for_jobs_and_pods(
    managed: tuple[Helm, Cluster], tmp_path: Path, monkeypatch: pytest.MonkeyPatch, state: dict[str, Any]
) -> None:
    driver, cluster = managed
    point = tmp_path / "snapshot"
    driver.capture(point)
    cluster.items = [state]
    monkeypatch.setattr(helm, "_TIMEOUT", 0)
    with pytest.raises(RuntimeError, match="writers"):
        driver.stop()
    monkeypatch.setattr(helm, "_TIMEOUT", 900)
    with pytest.raises(RuntimeError):
        driver.activate(point)
    cluster.items = [
        {"kind": "Job", "status": {"conditions": [{"status": "True", "type": "Failed"}]}},
        {"kind": "Pod", "status": {"phase": "Succeeded"}},
    ]
    cluster.state = "pending-upgrade"
    with pytest.raises(RuntimeError):
        driver.stop()
    cluster.state = "failed"
    driver.stop()
    assert not cluster.upgrades


def test_helm_never_scales_pending_release_or_claims(managed: tuple[Helm, Cluster]) -> None:
    driver, cluster = managed
    cluster.state = "pending-upgrade"
    with pytest.raises(RuntimeError):
        driver.stop()
    cluster.state = "deployed"
    cluster.workload["spec"]["volumeClaimTemplates"] = [{"metadata": {"name": "db"}}]
    with pytest.raises(RuntimeError):
        driver.stop()
    assert not any(c[1] == "scale" for c in cluster.calls)


def test_helm_fails_closed_when_termination_or_observation_is_pending(
    managed: tuple[Helm, Cluster], monkeypatch: pytest.MonkeyPatch
) -> None:
    driver, cluster = managed
    cluster.workload["status"]["observedGeneration"] = 6
    monkeypatch.setattr(helm, "_TIMEOUT", 0)
    with pytest.raises(RuntimeError, match="writers"):
        driver.stop()
    cluster.workload["status"]["observedGeneration"] = 7
    cluster.items = [{"kind": "Pod", "metadata": {"deletionTimestamp": "2026-12-16"}, "status": {"phase": "Running"}}]
    with pytest.raises(RuntimeError, match="writers"):
        driver.stop()
    cluster.items.clear()
    driver.stop()


@pytest.mark.parametrize("problem", ["ownership", "hpa", "builtin", "autoscaling", "secret", "tag", "hooks", "busy"])
def test_helm_refuses_unsafe_targets(managed: tuple[Helm, Cluster], tmp_path: Path, problem: str) -> None:
    driver, cluster = managed
    match problem:
        case "ownership":
            cluster.workload["metadata"]["annotations"]["meta.helm.sh/release-namespace"] = "wrong"
        case "hpa":
            cluster.hpa = [{"spec": {"scaleTargetRef": {"kind": "StatefulSet", "name": WORKLOAD}}}]
        case "builtin":
            cluster.values["postgresql"]["enabled"] = True
        case "autoscaling":
            cluster.values["autoscaling"] = {"enabled": True}
        case "secret":
            cluster.values.pop("auth")
        case "tag":
            cluster.workload["spec"]["template"]["spec"]["containers"][0]["image"] = "unverified:latest"
        case "hooks":
            cluster.corrupt = True
        case "busy":
            cluster.workload["status"]["readyReplicas"] = 1
    with pytest.raises(RuntimeError):
        _stage(driver, tmp_path / "new")
    assert not any(c[1] in ("scale", "upgrade") for c in cluster.calls)


def test_helm_rejects_replaced_uid_unrelated_job_and_corrupt_restore(
    managed: tuple[Helm, Cluster], tmp_path: Path
) -> None:
    driver, cluster = managed
    source, target = tmp_path / "original", tmp_path / "new"
    _stage(driver, target)
    driver.capture(source)
    cluster.workload["metadata"]["uid"] = "uid-2"
    with pytest.raises(RuntimeError):
        driver.stop()
    cluster.workload["metadata"]["uid"] = "uid-1"
    driver.stop()
    cluster.previous_job = _resource(OLD, True)
    cluster.previous_job["metadata"]["labels"][INSTANCE] = "unrelated"
    with pytest.raises(RuntimeError):
        driver.activate(target)
    (source / f"codex-lb-{OLD}.tgz").write_bytes(b"corrupt")
    assert not driver.available(source)
    with pytest.raises(RuntimeError):
        driver.ensure_available(source)
    path = target / "helm.json"
    path.write_text(path.read_text().replace(SECRET, "tampered"))
    assert not driver.available(target)
    assert not cluster.upgrades


def test_helm_fixed_invocation_hides_values(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    cfg = HelmConfig(
        driver="helm",
        release="sample",
        namespace="demo",
        context="test",
        workload=WORKLOAD,
        kubeconfig=tmp_path / "config",
    )
    for patch in ({"release": "--version"}, {"context": "-n"}, {"command": "debug"}, {"kubeconfig": "relative"}):
        with pytest.raises(ValidationError):
            HelmConfig.model_validate({**cfg.model_dump(), **patch})
    monkeypatch.setenv("HELM_NAMESPACE", "other")
    run = Mock(side_effect=subprocess.CalledProcessError(1, "command", stderr=SECRET.encode()))
    monkeypatch.setattr(helm.subprocess, "run", run)
    with pytest.raises(RuntimeError) as exc:
        Helm(cfg)._run("helm", "upgrade", "sample", values={"key": SECRET})
    args, opts = run.call_args
    assert args[0][:7] == ["helm", "--kubeconfig", str(cfg.kubeconfig), "--kube-context", "test", "--namespace", "demo"]
    assert SECRET not in str(exc.value) and SECRET not in str(args) and SECRET.encode() in opts["input"]
    assert "HELM_NAMESPACE" not in opts["env"] and not opts.get("shell") and opts["timeout"] > 0
