# Install the updater and control ingress

The first upgrade is manual. The published 1.27.6 application lacks
`app.updater.probe` and the `checks.version` field on `/internal/drain/status`.
Install a verified release that supports both before enabling
[dashboard updates](updates.md). The operator runs from a separate installation.
Upgrade the operator itself during planned maintenance.

This example assumes one Linux host with Nginx, systemd, Python 3.13 and
a dedicated application account and group named `codex-lb`. The application
listens on `127.0.0.1:2455`. Nginx must be the **only** entry point for
dashboard, API and WebSocket clients. Isolate the OAuth callback, alternative
ingress routes and any directly published ports. Keep your existing access
controls, TLS policy and security headers.

## Prepare the application

1. Schedule a maintenance window, pause new work and settle outstanding
   reservations. Stop all writers and take a verified, independent backup
   of the database, data, key and configuration. Check the
   [migration instructions](distribution.md#upgrading-to-1276).
2. Choose a [deployment configuration](update-deployments.md). Install the
   compatible application manually. The Python example uses a permanent
   bootstrap environment and a `current` link. Verify the application data,
   sign-in and readiness while public traffic stays isolated.
3. Choose a [backup strategy](update-backups.md). Cover all writable storage,
   including files outside the normal data directory. Rehearse a full update
   and restore on an isolated copy before enabling scheduled installation.

## Install the independent service

Use the [example operator configuration](examples/updater/operator.json) and
[systemd unit](examples/updater/codex-lb-updater.service) from the same revision
as the release. In a fresh root shell at the repository root, set `WHEEL` to the
absolute path of the verified release wheel. Use fresh dedicated paths. If a
path already exists, inspect it before proceeding.

```sh
set -eu
: "${WHEEL:?Set WHEEL to the verified local codexLB-up wheel}"
test -f "$WHEEL"
test ! -e /opt/codex-updater
test ! -e /etc/codex-lb-updater
test ! -e /var/lib/codex-lb-updater
test ! -e /var/lib/codex-lb-gate
test ! -e /etc/codex-lb/updater-client.json
test ! -e /etc/systemd/system/codex-lb-updater.service
umask 077
install -d -m 0700 /etc/codex-lb-updater /var/lib/codex-lb-updater
install -d -m 0755 /var/lib/codex-lb-gate
/usr/bin/python3.13 -m venv /opt/codex-updater
/opt/codex-updater/bin/python -I -m pip install --only-binary=:all: "${WHEEL}[updater]"
/opt/codex-updater/bin/python -I -m pip check
install -d -m 0700 /opt/codex-updater/hooks
install -m 0700 docs/examples/updater/gate.py /opt/codex-updater/hooks/gate
install -m 0600 docs/examples/updater/operator.json /etc/codex-lb-updater/operator.json
install -m 0644 docs/examples/updater/codex-lb-updater.service /etc/systemd/system/codex-lb-updater.service
```

Edit `/etc/codex-lb-updater/operator.json` before starting the service.
Check the `deployment`, `backup` and `traffic` sections. The sample host UID
`10001` must match the owner of the data directory and every file in it.
Confirm the actual paths and ownership before enabling the SQLite example.

```sh
stat -c '%u %a %n' /srv/codex/data /srv/codex/data/encryption.key /srv/codex/data/store.db
```

Use one dedicated state directory per deployment. Keep its mode at `0700` and
the operator configuration and token at `0600`. Keep them outside the software,
application data and configuration trees. Restrict writes to the unit,
interpreters, hooks and all parent directories to trusted administrators.
The journal binds saved state to the deployment and backup configuration.
Changing either requires a planned transition with the old recovery material
preserved.

## Connect the dashboard backend

Generate a random token and write its two copies without printing it.
The application reads only `/etc/codex-lb/updater-client.json`. The example
grants read access to a dedicated application group with no other members.
If a file already exists, the snippet stops instead of replacing it.

```sh
/usr/bin/python3.13 -I - <<'PY'
import grp
import json
import os
import secrets
import stat
from pathlib import Path

os.umask(0o077)
home = Path("/etc/codex-lb")
group = grp.getgrnam("codex-lb").gr_gid
if not home.exists():
    home.mkdir(mode=0o700)
    os.chown(home, 0, group)
    os.chmod(home, 0o750)
info = home.lstat()
if home.resolve() != home or not stat.S_ISDIR(info.st_mode) or info.st_uid != 0 or info.st_mode & 0o022:
    raise SystemExit("Use a root-owned configuration directory")
if not info.st_mode & 0o001 and (info.st_gid != group or not info.st_mode & 0o010):
    raise SystemExit("Grant the dedicated application group directory traversal first")
token = secrets.token_hex(32)
with Path("/etc/codex-lb-updater/token").open("x", encoding="ascii") as stream:
    stream.write(token + "\n")
with (home / "updater-client.json").open("x", encoding="ascii") as stream:
    json.dump({"endpoint": "http://127.0.0.1:9467", "token": token}, stream)
    stream.flush()
    os.fchown(stream.fileno(), 0, group)
    os.fchmod(stream.fileno(), 0o640)
PY
```

The client file contains an `endpoint` and a `token`. Use regular files with
private modes `0600` or `0400`, or group-readable `0640` or `0440` with a
dedicated group. Keep the file under 4096 bytes and use a unique token of
32–256 printable ASCII characters without spaces. Never put this credential
in a URL, browser, image, command argument, Git repository or public log.
The backend credential authorizes managed actions against this deployment.
Rotate both copies together and restart the independent service when idle.

### Containers and remote backends

Loopback inside a container or pod belongs to that workload. Use a private
HTTPS reverse proxy on the operator host for remote backends. Restrict it
to the intended clients. Forward only `/updates` and its operator subpaths
to `127.0.0.1:9467`, preserve the Authorization header, disable response
compression and use a trusted certificate. Keep this private route available
during maintenance. Set `endpoint` to the exact origin, for example
`https://updates.internal.example.com:9443`, without a trailing slash,
path or redirect. HTTP is allowed only on explicit loopback addresses.

Mount just the client file read-only into Docker or use a
[Kubernetes Secret](update-deployments.md#helm). The workload must never
receive operator settings, the journal, a Docker socket, kubeconfig or
backup credentials.

## Close ingress and verify the application

Review [gate.py](examples/updater/gate.py) and
[nginx.conf](examples/updater/nginx.conf). The Linux hook locks its dedicated
directory, checks ownership and renames a single marker atomically. Without
the `open` file, Nginx blocks new requests. Existing streams still need to
drain. The gate survives restarts.

Include the reviewed Nginx rules in the `http` context. Replace the hostname,
certificate paths and upstream. The same server block receives public HTTPS
and checks on `127.0.0.1:9468`. Keep the gate test ahead of any other returns.
The second listener checks the rule without forwarding to the application.
Block `/internal/` on every public route because a local reverse proxy can
appear to the application as a trusted loopback peer. Never publish the
operator port `9467` or the check port `9468`.

Initialize the closed marker **once** in the maintenance window. Test the
configuration and check the public URL independently. Substitute the real
public hostname. The following commands assume the systemd example. For
other deployments, replace the local probe command with the
[configured probe](update-deployments.md) and its final `ready` argument.

```sh
GATE=/opt/codex-updater/hooks/gate
PYTHON=/opt/codex-updater/bin/python
CONFIG=/etc/codex-lb-updater/operator.json
"$GATE" init
nginx -t
systemctl reload nginx
"$GATE" check
curl -sS -o /dev/null -w '%{http_code}\n' https://codex.example.com/health/ready
"$PYTHON" -I -B -m app.updater.probe --port 2455 ready
"$PYTHON" -I -B -m app.updater status --config "$CONFIG"
```

Expect `closed`, HTTP 503, the installed version and operator status
`ready` for that same version. On first use, `status` initializes the journal
from a live probe. Subsequent status calls use the journal. Run the CLI only
while the service is stopped because it acquires the same exclusive lock.
Confirm the database, encryption key, running version and worker state before
reopening traffic.

```sh
"$GATE" unfence
"$GATE" check
curl -fsS https://codex.example.com/health/ready
systemctl daemon-reload
systemctl enable --now codex-lb-updater.service
systemctl is-active codex-lb-updater.service
```

Expect `open` and a healthy public response. Sign in as an administrator and
open **Settings → Updates**. If a gate command fails, keep ingress isolated
and follow the [recovery procedure](updates.md#resolve-a-failed-operation).

## What the local probes check

Configure `traffic.gate_argv` and `traffic.probe_argv` with an **absolute
executable path** followed by fixed, trusted arguments. The operator calls
them directly without a shell. It appends `fence` or `unfence` to the gate
and `ready`, `drain` or `resume` to the probe. A wrapper must check all expected
instances, fail on missing or inconsistent results and print one version per
instance on success. Reserve standard output for version lines.

The sample uses 180 seconds for traffic control and a shorter 120-second
probe timeout to leave room for launching the command. A single readiness
attempt has at most 15 seconds. Verification retries until the traffic
timeout expires. Size storage hook timeouts separately.

The built-in probe runs in the application's network namespace and checks
loopback responses with HTTP 200 and JSON `status` equal to `ok`.

- `ready` reads `/internal/drain/status`, checks `checks.version` and both
  drain flags, then requires `checks.database` to be `ok` at `/health/ready`.
- `drain` starts a reversible drain with `POST /internal/drain/start`. It
  waits for `checks.in_flight` to reach `"0"` and, when the HTTP bridge is in
  use, for restart blockers and pending background cleanup to clear.
- `resume` calls `POST /internal/drain/stop` and checks readiness again.
  A committed process shutdown cannot be cancelled this way.

These checks supplement the traffic gate and writer shutdown. They cannot
detect independent workers that also access the same database. Keep those
workers stopped for the entire replacement.

[Deployment updates specification](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/deployment-updates/spec.md)
