# Dashboard updates

The web application cannot safely replace or verify its own process. A separate
Linux service manages one fixed deployment and owns the recovery journal. The
application has no host commands, deployment credentials or package manager.
It obtains a private origin and a scoped token from an operator-mounted file.
The operator accepts only version selections, recovery point IDs and policy
fields. A passwordless dashboard can still consult public release information.

## Operation and recovery

Use the existing installation process once to provision an application and an
operator that both support this protocol. The 1.27.6 release predates it. The
operator is deliberately separate from the environment it upgrades. It needs
independent maintenance. Two operators must never target the same workload.

The service follows stable releases unless the administrator includes beta
builds. Daily times use UTC. A failed automatic installation is not retried
on every check. A manual rollback or reconciliation disables auto-installation.
Check readiness and actual version before restoring traffic. If a command
or journal write has an uncertain outcome, repair the workload on the host,
verify all writers and then acknowledge the running version with the service
stopped. Do not edit the journal to bypass a recovery lock.

For example, keeping one version and three backups may yield one recovery
point with an active rollback action and two backup-only entries. A failed
replacement preserves the matched software and backup. A cleanup failure
after a successful replacement is reported independently. A subsequent
cleanup can finish pending removals, which cannot be selected for rollback.
Cleanup never prunes shared Docker layers, Helm release history, remote
artifacts or operator-provisioned Python environments. Keep independent,
tested off-host backups.

## Scope and limitations

The operator supports local Docker, Compose and Portainer Compose stacks,
separate pip or uv environments with systemd, and fixed Helm workloads
with an external database. The configured ingress gate and probe must
cover every replica and every writer. Shared writers, managed controllers,
remote Docker daemons, Swarm and arbitrary package repositories need a
different deployment procedure. Local SQLite snapshots cover the configured
private roots. External hooks own PostgreSQL and any additional storage.
Run a restore drill before enabling scheduled installation.

See [the operator guide](https://lok3rn3t.github.io/codexLB-up/updates/) for
the one-time setup, service examples and recovery checklist.

## Verification

The [Linux run](https://github.com/Lok3rn3t/codexLB-up/actions/runs/49821642460)
passed 188 POSIX and protocol tests, four container tests and two systemd
tests. The container tests used pinned images with a synthetic entry point
for Docker, Compose and a local Portainer-compatible project. A separate
container exercised the example Nginx rules over HTTPS. Closed traffic
returned 503, open traffic reached a test server and internal routes stayed
private. The two disposable systemd services ran test wheels installed with
pip and uv.

The dashboard and operator exchanged real HTTP requests on loopback while
the deployment driver simulated installation, rollback and cleanup. A live
application served the readiness, drain and resume probes. Separate restore
drills used SQLite and PostgreSQL. Helm 4.3.3 rendered the published 1.27.5
and 1.27.6 charts against simulated Kubernetes responses. These checks did
not use a production ingress, Portainer control plane or live cluster.

The browser captures use synthetic accounts and a simulated update service.
Version 1.27.7 is an example target.

- [Settings before](screenshots/settings-before.png) and [after](screenshots/settings-after.png)
- [Release and recovery controls](screenshots/updates-after.png)
- [Maintenance time](screenshots/updates-schedule.png)
- [Rollback confirmation](screenshots/updates-rollback.png)
- [Mobile layout](screenshots/updates-mobile.png)
