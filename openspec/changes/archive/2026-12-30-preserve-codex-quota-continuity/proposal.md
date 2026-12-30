## Why

A Codex thread can remain stuck on a limited account even though the same client can start a new chat. In a loopback reproduction, the HTTP bridge rejected a prior answer that was present after several Codex developer messages. An exhausted pool could also look like an unavailable owner.

## What Changes

- Extend the existing full-history verification to the native HTTP session bridge.
- Preserve local developer instructions and completed tool exchanges without executing them again.
- Distinguish an exhausted eligible pool from a single unavailable owner.
- Bound permanent recovery failures and retain the opportunity to supply verified history.
- Exercise the real client against synthetic provider traffic and document the remaining ownership limits.

## Capabilities

### Modified Capabilities

- `responses-api-compat` governs portable history, owner checks and quota errors.

## Impact

Account selection, HTTP and WebSocket recovery, tests and the routing guide. No new database state, environment variables or mandatory conversation recording.
