# Manual release installation

The footer checks the latest stable release. Deployment credentials, installation,
scheduling, backups, rollback and retention belong to the deployment owner.
See the [manual upgrade guide](https://lok3rn3t.github.io/codexLB-up/updates/).

## Compatibility with 1.27.7

The optional 1.27.7 operator runs in its own environment. Removing the
application integration cannot stop the host service or erase its policy.
Administrators should disable scheduled installations, wait for idle and
verify ingress before stopping it. Retain credentials and files needed for
recovery, including any active software environment.

During a replacement, the old Docker and Helm drivers invoke
`python -m app.updater.probe ready` inside the new workload. They compare
the returned version with the expected version before reopening traffic.
The small loopback command and `checks.version` on `/internal/drain/status`
keep this transition safe. The probe has no installation or scheduling code.
