## Why

The HTTP bridge and direct WebSocket relay can retry a request after the adapter
reports close code `1009`, which indicates a message-size rejection. Replaying
the same payload can exclude a healthy account and replace the original error
with `no_accounts`.

## What Changes

- Classify surfaced close code `1009` as terminal `payload_too_large`.
- Deliver the size error before retry selection and account-health updates.
- Use the existing finalizer to release reservations, stream leases, and
  response-create ownership and retire the rejected connection.
- Normalize the error to HTTP 400, `invalid_request_error`, and `param=input`
  while respecting the existing stream commitment boundary.
- Clear an earlier security-work retry error when the replacement connection
  explicitly reports a size rejection.

## Capabilities

### Modified Capabilities

- `responses-api-compat`: classify message-size rejection across HTTP, SSE,
  and direct WebSocket Responses routes.

## Impact

Adapt the merged upstream fix to this fork's existing continuity and terminal
cleanup paths. Regression coverage exercises actual proxy routes, including
same-account reuse and API-key reservation settlement.
[Upstream PR #2539](https://github.com/Soju06/codex-lb/pull/2539)

The larger transport discussion also covers image admission and native IPC.
This change addresses its close-code classification case.
[Related PR #2534](https://github.com/Soju06/codex-lb/pull/2534)
