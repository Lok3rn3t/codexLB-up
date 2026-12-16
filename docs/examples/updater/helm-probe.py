#!/opt/codex-updater/bin/python -I
"""Check every pod of one fixed-size StatefulSet, including after a partial drain."""

from __future__ import annotations

import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

from app.updater.releases import canonical_version

KUBECTL = (
    "/usr/local/bin/kubectl",
    "--kubeconfig=/etc/codex-lb-updater/kubeconfig",
    "--context=production",
    "--namespace=demo",
)
WORKLOAD = "sample-codex-lb-workload"
REPLICAS = 2
PROBE = ("/opt/venv/bin/python", "-B", "-m", "app.updater.probe", "--port", "2455", "--timeout", "120")


def pods() -> tuple[str, tuple[str, ...]]:
    raw = subprocess.check_output([*KUBECTL, "get", "statefulset", WORKLOAD, "-o", "json"], timeout=2)
    resource = json.loads(raw)
    if (
        resource["metadata"]["name"] != WORKLOAD
        or resource["spec"]["replicas"] != REPLICAS
        or resource["spec"].get("ordinals", {}).get("start", 0) != 0
    ):
        raise RuntimeError("Unexpected StatefulSet configuration")
    uid = resource["metadata"]["uid"]
    names = tuple(f"{WORKLOAD}-{i}" for i in range(REPLICAS))
    raw = subprocess.check_output([*KUBECTL, "get", "pod", *names, "-o", "json"], timeout=2)
    podset = json.loads(raw)
    items = podset.get("items", [podset])
    by_name = {item["metadata"]["name"]: item["metadata"] for item in items}
    if set(by_name) != set(names) or any(
        meta.get("deletionTimestamp")
        or not any(ref["uid"] == uid and ref.get("controller") for ref in meta["ownerReferences"])
        for meta in by_name.values()
    ):
        raise RuntimeError("Expected pods were replaced or are terminating")
    return uid, tuple(by_name[name]["uid"] for name in names)


def main(action: str) -> None:
    if action not in ("ready", "drain", "resume"):
        raise ValueError("Unexpected probe action")
    before = pods()

    def check(index: int) -> str:
        args = [*KUBECTL, "exec", f"{WORKLOAD}-{index}", "-c", "codex-lb", "--", *PROBE, action]
        result = subprocess.check_output(args, timeout=135 if action == "drain" else 5)
        return canonical_version(result.decode("ascii").strip())

    with ThreadPoolExecutor(max_workers=REPLICAS) as pool:
        versions = list(pool.map(check, range(REPLICAS)))
    if pods() != before or len(set(versions)) != 1:
        raise RuntimeError("Pod membership or reported version changed")
    for version in versions:
        print(version)


if __name__ == "__main__":
    try:
        if len(sys.argv) != 2:
            raise ValueError("Expected one action")
        main(sys.argv[1])
    except (KeyError, TypeError, ValueError, OSError, RuntimeError, subprocess.SubprocessError):
        sys.exit("Replica check failed")
