# Getting Started

Start with a new data directory. If you already run codex-lb or codexLB-up,
read the [upgrade and backup instructions](distribution.md) before replacing it.

## Quick Start

```bash
# Docker (recommended)
docker volume create codex-lb-data
docker network inspect codex-lb-net >/dev/null 2>&1 || docker network create codex-lb-net
docker run -d --name codex-lb --network codex-lb-net \
  -p 127.0.0.1:2455:2455 -p 127.0.0.1:1455:1455 \
  -v codex-lb-data:/var/lib/codex-lb \
  ghcr.io/lok3rn3t/codexlb-up:latest

# or uvx (Python 3.13 or newer)
uvx --from codexLB-up codex-lb

# or Nix
nix run github:Lok3rn3t/codexLB-up
```

Open [localhost:2455](http://localhost:2455) and select **Add account**.
The Python distribution is `codexLB-up`. It installs the `codex-lb` command.
Keep its environment separate from the upstream package.

Follow [Client Setup](client-setup.md) to connect your editor or CLI.

## Remote setup (bootstrap token)

When accessing the dashboard remotely for the first time, a bootstrap token is required to set the initial password.

**Auto-generated (default):** On first startup (no password configured), the server generates a one-time token and prints it to logs:

```bash
docker logs codex-lb
# ============================================
#   Dashboard bootstrap token (first-run):
#   <token>
# ============================================
```

Open the dashboard → enter the token + new password → done. The token is shared across replicas and remains valid until a password is set. In multi-replica setups, replicas must share the same encryption key (the Helm chart default) for restart recovery to work — see [Kubernetes deployment](deployment/kubernetes.md).

**Manual token**. You can also set `CODEX_LB_DASHBOARD_BOOTSTRAP_TOKEN`
in your deployment's secret store before first startup. The example keeps
both ports on loopback for use with a local reverse proxy or SSH tunnel.
Set the variable in the host environment before you run the command.

```bash
docker network inspect codex-lb-net >/dev/null 2>&1 || docker network create codex-lb-net
docker run -d --name codex-lb --network codex-lb-net \
  -e CODEX_LB_DASHBOARD_BOOTSTRAP_TOKEN \
  -p 127.0.0.1:2455:2455 -p 127.0.0.1:1455:1455 \
  -v codex-lb-data:/var/lib/codex-lb \
  ghcr.io/lok3rn3t/codexlb-up:latest
```

**Local access** (localhost) bypasses bootstrap entirely — no token needed.

Running behind a reverse proxy or exposing codex-lb to other machines? See [Remote Access](deployment/remote.md) and [Authentication](authentication.md).

---

*Spec: [deployment-installation](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/deployment-installation)*
