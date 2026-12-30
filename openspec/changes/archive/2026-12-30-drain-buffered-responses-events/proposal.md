## Why

A native reader can hand the event loop one ready event each turn. The heartbeat wrapper can fall behind it and fill a bounded queue even when the client reads immediately.

## What Changes

Let the outstanding read run once before installing a proxy waiter. Retrieve the read result on cancellation even when the read finishes first.

## Capabilities

### Modified Capabilities

- `responses-api-compat` covers delivery, idle deadlines and cleanup for streaming responses.

## Impact

The shared SSE keepalive iterator and its tests. No schema, configuration, timeout or wire-format change.
