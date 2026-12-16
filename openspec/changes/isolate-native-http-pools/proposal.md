## Why

Direct native HTTP requests from unrelated Codex accounts can share one physical upstream HTTP/2 connection. A transport-level failure on that connection can terminate streams belonging to multiple accounts.

## What Changes

- Partition native HTTP connection reuse by the local account identity for direct streaming and compact requests.
- Include quota planner probes and automation pings. Resolve the planner's account route before dispatch and stop when a required proxy is unavailable.
- Bound the worker's cache across all account and transport keys without interrupting active requests.

## Capabilities

### New Capabilities

### Modified Capabilities

- `outbound-http-clients` gains account isolation for direct native HTTP connections.

## Impact

The Python-to-Rust request contract carries an optional internal account pool key.
