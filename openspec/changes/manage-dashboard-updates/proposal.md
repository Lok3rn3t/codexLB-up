# Proposal

## Why

The dashboard already detects a stable release. Operators must still coordinate a
drain, backups, migration, verification and retention manually. These steps are
particularly error-prone when replacing the process that serves the dashboard.

## What Changes

- Add an opt-in Updates section in Settings with stable and beta discovery,
  explicit installation, an optional maintenance time, progress and history.
- Provide a separate operator-run updater. Keep deployment credentials and
  process control outside the web application. Use a fixed deployment plan for
  Docker Compose, standalone Docker, Portainer, Python/uv or Helm.
- Check release identity, isolate backups, verify readiness and version before
  resuming traffic, and recover with matching software and data after failure.
- Show managed storage and support scoped manual and automatic cleanup with
  configurable version and backup retention. Preserve existing release links
  and manual upgrades on unmanaged deployments.

## Capabilities

### New Capabilities

- `deployment-updates` covers authorized, restart-safe release operations and retention.

### Modified Capabilities

None. Existing version discovery, distribution and default startup remain compatible.

## Impact

Adds dashboard API routes, UI, an optional external process, deployment examples,
tests, and operator documentation. No change to application tables, published
versions or existing deployment permissions.
