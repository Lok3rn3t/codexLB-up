# Design

## Context

A self-replacing process cannot reliably report completion or undo a failed
start. Deployments use different supervisors and storage. The existing runtime
API is a cached notification endpoint and remains available.

## Goals / Non-Goals

Provide one administrator flow and one independent state owner. Defer actual
host access to explicit local deployment configuration. Do not grant the
dashboard a Docker socket, Kubernetes credentials, or a general command API.
Do not replace production automatically on installing this feature.

## Decisions

- Run the updater outside the workload. Use a narrow authenticated local or
  HTTPS management connection from the backend. Credentials come from a file,
  never from the browser. Keep the backend policy independent of the agent.
- Resolve only this fork's official releases. Revalidate a selected candidate
  before applying it. Identify a deployed revision separately from its moving
  channel alias. Use verified distribution metadata and immutable references.
- Persist one updater state directory per deployment, outside application
  backups. Serialize actions and changes to policy. A worker interrupted in a
  critical section must signal operator recovery. A retry must not replay a
  destructive operation.
- Adapt host-specific lifecycle steps using installed deployment drivers with
  administrator-supplied configuration. An administrator may supply executable
  hooks for platform-specific fencing, backups and restores. Use argv without
  a shell. Do not expose secrets, local paths or command output to the UI.
- Hold back traffic while writers are stopped, backups made and the replacement
  checked. Preserve the previous version together with its backup. Protect the
  in-progress safety point even if retention is zero. Never force-remove
  Docker resources or call a system-wide cleanup.
- Show progress, disconnection, history and an explicit data-loss warning.
  The dashboard can disappear briefly during replacement. On reconnect,
  compare the running version before refreshing the client.

## Risks / Trade-offs

- Backup quality is deployment-specific. Validate local snapshots and require
  documented operator checks for external backups before replacement.
- Changing schemas makes a binary-only rollback unsafe. Restore the matching
  snapshot and warn about newer writes. A failed restore keeps traffic fenced.
- A privileged deployment helper is sensitive. Keep its listener private,
  use scoped credentials, validate all message shapes and refuse unsigned-in
  dashboard users. Test failure and restart paths as well as the success path.

## Migration Plan

Ship a disabled integration without changing existing installations. The first
upgrade and setup of the independent service are manual. Operators can remove
the connector and continue to use existing distribution packages. Preserve the
state directory and recovery material until the deployment has been verified.
