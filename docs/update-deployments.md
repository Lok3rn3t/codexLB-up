# Choose a deployment for dashboard updates

Choose **one** `deployment` object in
[operator.json](examples/updater/operator.json). Match the running installation
and follow the [first installation guide](update-setup.md). Set
`traffic.probe_argv` for that deployment. The examples use absolute executable
paths and fixed arguments. Adjust those paths on the operator host and check
the resulting command with `ready` appended. Use a trusted, independent
`traffic.gate_argv` to block every entry point during replacement.

## Python and uv

Both drivers manage a dedicated Linux systemd system service. The updater
owns the installation root, `versions` and the environments. The application
account needs read and execute access. Keep writable data, state, secrets and
the updater's own installation elsewhere.

### Create the first application environment

Choose a fresh absolute directory without symlink components. Set `WHEEL` to
the verified local application wheel for a release containing the new probe.
The published 1.27.6 wheel is too old. As the operator, create the environment
at its permanent path. Do not move it afterward because console scripts embed
the interpreter path.

Use pip for this initial environment even if future updates use uv. The
updater tightens permissions on uv's empty `.lock` only in a newly staged
environment it owns. It refuses group- or world-writable files in an
operator-provided installation.

```sh
set -eu
: "${WHEEL:?Set WHEEL to a compatible release wheel}"
test -f "$WHEEL"
test ! -e /opt/codex-lb
umask 022
install -d -m 0755 /opt/codex-lb /opt/codex-lb/versions
/usr/bin/python3.13 -m venv /opt/codex-lb/versions/bootstrap
/opt/codex-lb/versions/bootstrap/bin/python -m pip install --only-binary=:all: "$WHEEL"
/opt/codex-lb/versions/bootstrap/bin/python -m pip check
ln -s versions/bootstrap /opt/codex-lb/current
```

Point the existing `codex-lb.service` unit directly at the link. This excerpt
assumes a dedicated application account and a private environment file. Keep
your existing data paths and settings. For the example SQLite layout set
`CODEX_LB_DATA_DIR=/srv/codex/data` there and confirm the resolved database
and key paths.

```ini
[Service]
User=codex-lb
EnvironmentFile=/etc/codex-lb/service.env
ExecStart=/opt/codex-lb/current/bin/codex-lb --host 127.0.0.1 --port 2455
Restart=on-failure
```

Reload systemd, start the service and verify the version and readiness.
Allow the updater to query, stop and start this unit using
`/usr/bin/systemctl`. Use `KillMode=control-group` or `KillMode=mixed`.
The driver checks `ExecStart` and must be able to inspect the running
process through `/proc/<MainPID>/cmdline` and `/proc/<MainPID>/exe`.
It requires a direct launch and zero main and control PIDs after stopping. User units,
wrapper scripts, Windows services and one-off `uvx` or `pipx` launches
require manual management.

### Select the installer

For standard Python and pip, use the following deployment.

```json
{
  "driver": "python",
  "root": "/opt/codex-lb",
  "python": "/usr/bin/python3.13",
  "unit": "codex-lb.service"
}
```

For uv, set its absolute path. This example also enables metrics and tracing.

```json
{
  "driver": "uv",
  "root": "/opt/codex-lb",
  "python": "/usr/bin/python3.13",
  "uv": "/usr/local/bin/uv",
  "unit": "codex-lb.service",
  "extras": ["metrics", "tracing"]
}
```

Both drivers accept `extras`. The default is empty. Keep the base Python
interpreter installed and select the same extras used by the application.
Use the independent operator interpreter to check the local service.
The following object belongs inside `traffic` alongside `gate_argv`.

```json
{
  "probe_argv": [
    "/opt/codex-updater/bin/python", "-I", "-B", "-m", "app.updater.probe",
    "--port", "2455", "--timeout", "120"
  ]
}
```

The updater checks the GitHub asset digest, package identity and
`SHA256SUMS.txt`. It creates an environment per release, resolves binary
dependencies from public PyPI and runs dependency checks before switching
the `current` link. Private package indexes, source builds and automatic
interpreter downloads are disabled.

Recovery relies on the exact installed environment. Editing packages in
place can invalidate a recovery point. Cleanup preserves the bootstrap
environment and releases an updater-created environment only after the last
retained reference is gone and the running service no longer uses it.
Storage counts each owned environment once and excludes bootstrap and
bytecode caches.

## Docker, Compose and Portainer

Run the operator on the Docker host with the Docker CLI and a local Engine
Unix socket supporting API v1.44. Set `socket_path` when the socket differs
from `/var/run/docker.sock`. Adjust both the driver and probe. Access to this
socket can grant host administrator privileges. Keep it out of the application.

Use an official fork image with persistent, writable storage mounted at
`/var/lib/codex-lb`. Use a named volume or explicit bind mount. Inspect the
actual host path and ownership before configuring
[SQLite backups](update-backups.md#single-host-sqlite).
For a named volume, check its location on the operator host.

```sh
/usr/bin/docker volume inspect codex-lb-data --format '{{ .Mountpoint }}'
```

Keep published ports private and mount only the dashboard client credential
read-only. For a Compose service behind Nginx on the same host, adapt the
existing service definition **before** enrollment. Set the private HTTPS
endpoint in the client file and grant read access to the container's
actual host-mapped UID or GID.

```yaml
ports:
  - "127.0.0.1:2455:2455"
volumes:
  - codex-lb-data:/var/lib/codex-lb
  - /etc/codex-lb/updater-client.json:/etc/codex-lb/updater-client.json:ro
```

### Standalone Docker

```json
{
  "driver": "docker",
  "container": "codex-lb"
}
```

Set the following `probe_argv` under `traffic`. It executes the probe inside
the container so the loopback-only drain routes stay private.

```json
{
  "probe_argv": [
    "/usr/bin/docker", "--host", "unix:///var/run/docker.sock",
    "exec", "--workdir", "/app", "codex-lb",
    "/opt/venv/bin/python", "-B", "-m", "app.updater.probe",
    "--port", "2455", "--timeout", "120"
  ]
}
```

The driver requires an existing named container. Avoid automatic removal,
privileged mode, anonymous volumes, dynamically assigned host ports and
shared container network namespaces. The operator saves the port bindings,
restart policy, aliases, volumes and environment overrides. It replaces
only the selected container. Use its name because the ID changes.

### Docker Compose

```json
{
  "driver": "compose",
  "compose_file": "/srv/codex-lb/docker-compose.prod.yml",
  "project": "codex-lb",
  "service": "server"
}
```

Use one running service replica and the Compose plugin with JSON configuration
and per-service hash support. Match the current project name, absolute file
path, environment and service. A changed service hash, a local build or
multiple matches blocks replacement. The updater saves the resolved
configuration and recreates the selected service with a verified image
digest without starting dependencies.

```json
{
  "probe_argv": [
    "/usr/bin/docker", "--host", "unix:///var/run/docker.sock",
    "compose", "--project-name", "codex-lb",
    "--file", "/srv/codex-lb/docker-compose.prod.yml",
    "exec", "-T", "--workdir", "/app", "server",
    "/opt/venv/bin/python", "-B", "-m", "app.updater.probe",
    "--port", "2455", "--timeout", "120"
  ]
}
```

### Portainer

```json
{
  "driver": "portainer",
  "compose_file": "/srv/portainer/codex-lb/compose.yml",
  "project": "codex-lb",
  "service": "server"
}
```

Use the Compose probe above with `--file` set to
`/srv/portainer/codex-lb/compose.yml`. This driver supports a local standalone
Compose stack visible in Portainer. The original files, environment and direct
Engine access must be available on the operator host. Remote Portainer APIs,
Swarm and competing GitOps controllers require another deployment procedure.
Disable other automatic redeployments. Reconcile the saved image digest before
using Portainer or Compose to redeploy the original file.

### Container recovery

The operator checks the release image metadata and immutable digest. Protect
the recorded deployment configuration because it may contain credentials.
Retain the local image cache and the dedicated
`localhost/codex-lb-updater:keep-...` tags. A system-wide prune can break
rollback. Cleanup verifies the image ID before releasing a tag. It never
requests volume removal or registry deletion. Shared image and layer caches
are excluded from the managed storage total.

## Helm

Run the updater outside the release. Install `codexLB-up[updater]`, Helm and
`kubectl` on the operator host. Give the operator a trusted, namespace-scoped
kubeconfig. Keep the kubeconfig, journal and backup credentials outside the
application pods. Check the actual StatefulSet with
`kubectl get statefulsets -n demo`.

```json
{
  "driver": "helm",
  "kubeconfig": "/etc/codex-lb-updater/kubeconfig",
  "context": "production",
  "namespace": "demo",
  "release": "sample",
  "workload": "sample-codex-lb-workload"
}
```

Install [helm-probe.py](examples/updater/helm-probe.py) as
`/opt/codex-updater/hooks/helm-probe` with mode `0700`. Adjust the kubectl
path, kubeconfig, context, namespace, StatefulSet and expected replica count.
The example checks two replicas with ordinals starting at zero. It validates
pod identities before and after probing the expected instances concurrently.

```json
{
  "probe_argv": ["/opt/codex-updater/hooks/helm-probe"]
}
```

The operator needs access to read the StatefulSet and its scale, update the
scale, read pods, perform `pods/exec`, list HPAs and Jobs and manage the
release through Helm. Helm needs access to its release Secrets, rendered
resources and migration Job. Keep the application Service behind the same
traffic gate as every other route.

### Mount the dashboard credential

Create a dedicated Secret named `codex-updater-client` containing the
`updater-client.json` key with the private HTTPS origin and operator token.
Use your secret-management process. Do not put the token in chart values.
The chart accepts the following values for an application running as UID
and group 1000. Confirm the actual group can read the file.

```yaml
podSecurityContext:
  fsGroup: 1000
extraVolumes:
  - name: updater-client
    secret:
      secretName: codex-updater-client
      defaultMode: 0440
extraVolumeMounts:
  - name: updater-client
    mountPath: /etc/codex-lb
    readOnly: true
```

Reserve this directory for the client file. Mount the whole Secret volume
so Kubernetes can rotate it. Avoid `subPath` mounts for this credential.

### Helm requirements and limits

- Enroll a healthy, existing release of the official `codex-lb` chart on
  Kubernetes 1.32 or newer. Set `image.digest` to the official multi-platform
  GHCR digest for that exact version. A tag alone cannot identify the
  software to restore. Both the installed and target versions must still
  have a downloadable chart and a verifiable image when preparing an update.
- Use an external PostgreSQL database with `postgresql.enabled=false` and an
  existing `auth.existingSecret`. The default keys are `database-url` and
  `encryption-key`. Keep `dbInit.enabled` and `externalSecrets.enabled` off.
  The updater does not upgrade a bundled database or rotate secrets.
- Keep the chart's migration Job and schema gate enabled and
  `config.databaseMigrateOnStartup=false`. Set the Job deadline below 900
  seconds. Use the manual maintenance procedure for longer migrations.
- Set `autoscaling.enabled=false` and remove any HPA targeting this
  StatefulSet before enrollment. Suspend other reconcilers and stop any
  additional writers sharing the database. Keep them suspended until the
  operation completes. Keep the chart's default zero rolling-update partition
  and use a fixed replica count. Workloads with `volumeClaimTemplates` are
  ineligible because scaling them down can delete storage.
- Configure the probe command to check **every** expected application replica.
  It must fail on missing pods and print a version per pod. During a drain,
  require every replica to finish outstanding requests. Keep the traffic gate
  independent of the application Service so it stays closed during replacement.
- Use external backup hooks to save, validate and restore PostgreSQL,
  application configuration and the matching encryption key together.
  Rehearse the restore on an isolated copy. Keep both image digests
  available to the cluster throughout the rollback window.

The updater verifies both chart packages and retains the previous chart,
values and image reference locally. It scales the selected StatefulSet to
zero and waits for its controller, pods and migration Jobs to stop. During
installation the chart migrates the database before starting the replacement
replicas. A restore uses the saved package with hooks disabled **after**
restoring the matching data. Both operations add a Helm revision and leave
history pruning to the operator. Cleanup removes only local updater files.

If Helm reports a pending operation, a writer remains active, or the
StatefulSet UID changes, keep traffic fenced. Inspect `helm status`,
`kubectl get statefulsets,pods,jobs,hpa` and the database before manual
recovery. A standalone `helm rollback` cannot restore the old database
schema or undo a credit conversion.

[Deployment updates specification](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/deployment-updates/spec.md)
