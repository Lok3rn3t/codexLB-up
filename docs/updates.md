# Manual upgrades

The dashboard footer links to the [latest stable release](https://github.com/Lok3rn3t/codexLB-up/releases/latest).
The version check is read-only. You choose when to install a release and
which backups and older versions to keep.

1. If you installed the optional 1.27.7 service, [retire it first](#retire-the-1277-service).
   Otherwise skip this step.
2. Read the release notes and the [migration checklist](distribution.md).
   Pause new requests, let existing work finish and stop all writers.
   Back up the database, data directory, encryption key and deployment
   configuration together. Verify that you can restore them.
3. Upgrade the application using your original installation method.
   For Python, install the pinned package in the service environment.
   For [Docker](deployment/docker.md), pull the image and recreate the
   container with its existing storage, secrets and network. Pulling
   `latest` alone leaves the running container unchanged.
   For [Kubernetes](deployment/kubernetes.md), upgrade the chart with your
   existing values and follow its migration procedure.
4. Confirm the expected version on each replica and check `/health/ready`.
   Verify sign-in, account access and usage history before resuming traffic.

## Retire the 1.27.7 service

**Only follow these steps if you set up the separate operator.** A standard
1.27.7 installation did not start it. Upgrading the application leaves the
operator and its saved schedule on the host. It can keep installing releases
even after the dashboard controls disappear.

1. While still on 1.27.7, open **Settings → Updates**, turn off **Install updates
   automatically**, select **Save policy** and verify the saved policy.
   If the application has already been upgraded, check the service and its
   journal directly on the host.
2. Wait for any installation, recovery or cleanup to finish. Confirm that the
   service is idle, all replicas are healthy and ingress has reopened. If an
   operation failed or traffic remains blocked, follow the
   [1.27.7 recovery procedure](https://github.com/Lok3rn3t/codexLB-up/blob/v1.27.7/docs/updates.md#resolve-a-failed-operation)
   before proceeding. Leave the service stopped after recovery.
3. Disable the idle operator in its service manager. For the 1.27.7 example
   systemd unit, run the following on the operator host.

    ```sh
    sudo systemctl disable --now codex-lb-updater.service
    systemctl is-active codex-lb-updater.service
    systemctl is-enabled codex-lb-updater.service
    ```

    Expect `inactive` and `disabled`. Both checks return a nonzero exit code
    for those states. Remove any separate automation that restarts the service.
4. Remove operator access from the application deployment, including the
   `/etc/codex-lb/updater-client.json` mount and any private forwarding rule.
   Retire the operator token. Keep the application encryption key. If Nginx
   uses the old traffic gate, replace that rule under controlled maintenance,
   validate and reload the configuration and verify access before retiring
   the gate. Deleting the gate marker can interrupt traffic.
5. Keep the journal, backup files, recovery credentials and any software still
   used by the application, including the target of a Python `current` link.
   Check deployment references before removing any files. The application
   never deletes these resources.

## Restore a recovery point

Keep a tested independent backup. To roll back, stop all writers, preserve
the current state and restore the matching database, files, key and software
together. A restore can discard newer writes. Use the
[1.27.7 backup reference](https://github.com/Lok3rn3t/codexLB-up/blob/v1.27.7/docs/update-backups.md)
to identify old recovery material. Verify readiness and stored data before
reopening traffic.

[Deployment updates specification](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/deployment-updates/spec.md)
