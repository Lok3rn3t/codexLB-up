## Why

The owner is retiring automatic deployment management. Users should control their own installations and retain the dashboard's existing release notification. An independent service from 1.27.7 can outlive the application, so users who enabled it need a safe exit path.

## What Changes

- Remove the privileged operator, installer, automatic scheduling, managed backups, rollback, cleanup and dashboard controls.
- Retire the deployment API and packaging extra. Retain the passive version lookup and the loopback health probe used by upgrades already in progress.
- Document manual upgrades and how to retire the old service without deleting recovery material.

## Impact

This retires the optional 1.27.7 deployment interface. No application data migration or change to request handling, client settings, account refresh or release publication is planned. Existing host services require an explicit administrator action.
