## Why

Two concurrent first requests can each create a proxy on the same application. Replacing the first proxy loses access to its completed output evidence. A complete Codex continuation can then fail with an owner error despite an eligible peer.

## What Changes

- Serialize first initialization and retain the existing fast path for requests with a ready service.
- Cover simultaneous native conversations with different API keys, a failed first initialization and reuse by HTTP and WebSocket dependencies.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `responses-api-compat` retains verified history during concurrent first requests.

## Impact

The dependency resolver and its tests change. This introduces no setting, database change, API shape or new storage.
