# Dashboard updates

Use **Settings → Updates** to check releases, install a newer build and restore a
previous version together with its data. The section opens directly at
`/settings#updates` for users with `security:write`. To make changes, sign in
with an administrator account and complete any required identity check.

**Upgrading from 1.27.6 or earlier?** Plan one manual upgrade first. The published
1.27.6 build cannot report the version required by the new updater. Review the
[existing database migration steps](distribution.md#upgrading-to-1276), then
follow the [first installation guide](update-setup.md) with a compatible release.

Without an operator, use **Release notes** and the
[manual installation instructions](distribution.md). The footer still checks
the latest stable release. The dashboard never starts a privileged service.
An operator on a Linux host controls one deployment, keeps its own journal
and continues working if the application or browser disconnects.

## Install a release

1. Expand **Updates**, choose **Stable** or **Beta**, then select **Save policy**
   if you changed a setting. **Stable** is the default. **Beta** includes
   eligible prereleases and may select a newer stable build.
2. Select **Check for updates** and read **Release notes**. Verify the
   maintenance window, migration requirements and available storage.
3. Select **Install** and confirm the displayed version. The operator checks
   the release again. If the target changed, refresh and review it again.
4. Keep the tab open. Brief connection failures are expected while the
   application restarts. Review **Operation history** before retrying a request
   whose result is unclear. When prompted, select **Reload dashboard**.

The operator accepts releases published by
[Lok3rn3t/codexLB-up](https://github.com/Lok3rn3t/codexLB-up/releases).
It checks the target and active versions, prepares the verified package or
image, closes ingress, drains requests and stops the managed writers. It saves
a checked recovery point before starting the replacement. It verifies the
version and database readiness on every configured instance before reopening
traffic. Keep all other writers stopped during the operation.

## Schedule installations

Automatic installation starts **off**. Enable **Install updates automatically**,
choose the release channel and schedule, save the policy and confirm. A later
installation can interrupt requests without another prompt.

| Schedule | Behavior |
| --- | --- |
| **When available** | Check once per 15-minute UTC window. The first check can run immediately. |
| **Daily** | Check during the selected UTC minute. If the operator is offline then, the next opportunity is the next scheduled day. |

One operator runs one job at a time. It records attempted versions to avoid
repeated automatic installation of a failing target. Investigate the failure
before a manual retry. A successful rollback or manual recovery acknowledgement
turns off automatic installation.

## Restore a recovery point

**A rollback can discard every write made after the selected backup.** Check
the timestamp and version in **Recovery points**, choose **Roll back**, read the
warning and acknowledge the data loss. The operator checks the saved software
and backup, then takes a new safety backup before restoring the selected pair.
A **Backup only** entry cannot start a dashboard rollback. A missing, expired
or invalid artifact can also prevent restoration.

Configure **Local retention** before the first update.

| Setting | Default | Accepted values |
| --- | --- | --- |
| Clean up after a successful update | On | On or off |
| Previous versions | 1 | 0–10 |
| Backups | 3 | 1–100 |
| Backup age (days) | 7 | 1–365 |

The count and age limits both apply. Before deleting excess points, cleanup
checks the retained backup checksums and verifies retained software.
**Zero previous versions can remove
every dashboard rollback option** even if some backups remain. **Clean up**
applies the saved limits immediately after confirmation. Automatic cleanup
runs after a successful replacement. It skips failed or recovered attempts.
Managed storage covers local updater files and owned software environments.
Shared Docker layers, external backups and database-server storage need
separate monitoring. Keep an independent, tested backup off the host.

Before deleting older copies, the updater verifies the retained files and
checks that the corresponding software is available. It records planned
removals in its private journal. If cleanup stops partway through, fix the
storage problem and run **Clean up** again. A pending removal cannot be used
for rollback. Changing the limits does not undo a removal already in progress.

## Resolve a failed operation

The last 50 results are stored on the operator host. If the dashboard cannot
reconnect, inspect the operator service and its private journal.

| Result | Next action |
| --- | --- |
| **Failed** | Check release availability, storage, permissions and the traffic or drain checks. Verify the running version before retrying. |
| **Failed, previous version restored** | The replacement failed and the original software and data passed recovery checks. Investigate the failed release before trying again. |
| **Manual recovery required** | Keep ingress closed. Verify all writers, the active version, schema, key and recovery files on the host. An interrupted operation is never replayed automatically. |
| **Completed** with a cleanup warning | The replacement succeeded. Check local recovery material and free space before retrying cleanup. |

If the operator cannot prove that all writers stopped, the gate may remain
closed. When reopening traffic fails, first establish whether any new writes
were accepted. Restoring an earlier snapshot blindly could discard those writes.

### Acknowledge manual recovery

Use the following commands on the [example operator host](update-setup.md)
only after resolving the underlying problem. Stop the operator service so
the host CLI can acquire the exclusive journal lock. Preserve the journal and
backups. Never delete state to clear an error.

```sh
systemctl stop codex-lb-updater.service
PYTHON=/opt/codex-updater/bin/python
CONFIG=/etc/codex-lb-updater/operator.json
"$PYTHON" -I -B -m app.updater status --config "$CONFIG"
```

Verify the running version independently and set `EXPECTED` to that exact
version. Check the database, key, account access and any external storage.
Use `reconcile` only when the state requires recovery and the deployment is
healthy. It checks the live version and records the operator's decision.
It cannot repair data, change the running software or reopen ingress.

```sh
: "${EXPECTED:?Set EXPECTED to the independently verified running version}"
"$PYTHON" -I -B -m app.updater reconcile --config "$CONFIG" --expect-version "$EXPECTED"
/opt/codex-updater/hooks/gate check
```

If the gate reports `closed` and all checks passed, run
`/opt/codex-updater/hooks/gate unfence`. Verify the public service, start
`codex-lb-updater.service` and review the dashboard before enabling automation.

## Operator guides

- [Initial setup and Nginx traffic control](update-setup.md)
- [Python, uv, Docker, Compose, Portainer and Helm deployments](update-deployments.md)
- [SQLite snapshots and PostgreSQL recovery hooks](update-backups.md)

[Deployment updates specification](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/deployment-updates/spec.md)
