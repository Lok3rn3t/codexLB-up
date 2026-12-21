## Why

An accepted Responses WebSocket currently tells Codex nothing about the upstream frame budget. Large image-heavy turns can fail locally even though the same input fits the raw HTTP route. Generic size errors also send users back to compaction when compaction itself cannot proceed.

## What Changes

- Advertise the automatic HTTP routing threshold to compatible clients during the Responses upgrade. Keep explicit transport choices, required capabilities and existing denial checks intact.
- Distinguish HTTP body limits, hosted computer screenshots and upstream frame limits in recovery advice. Preserve the status and error codes.
- Keep existing ingress limits, payload preservation rules and account ownership.

## Capabilities

### Modified Capabilities

- `responses-api-compat` — size negotiation and recovery on oversized requests.

## Impact

The two Responses upgrades, HTTP ingress diagnostics, compact and WebSocket validation, tests and operator guidance. No new settings, database changes or retry loops.
