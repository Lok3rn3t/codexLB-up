# Match native Codex stream liveness and retry advice

## Why

Codex 0.179.0 measures SSE idleness between parsed events. Comments keep
some intermediaries active but do not reset that client timer. On direct
HTTP, including oversized WebSocket fallback, a healthy turn can therefore
time out. After HTTP headers are committed, a standalone SSE retry field
also leaves the client unaware of a server-directed cooldown.

## What Changes

- Send a delayed, payload-free `codex.keepalive` event during idle gaps
  on direct native subscription Responses streams.
- Include a validated `Retry-After` in native error events built from a
  proxy exception after the HTTP response has started.
- Keep normal startup errors, upstream terminal events, HTTP bridge timing,
  SDK streams, source streams and WebSocket routing unchanged.

## Capabilities

### Modified Capabilities

- `responses-api-compat` covers native Responses HTTP delivery.

## Impact

The change reuses the dashboard keepalive interval and existing HTTP retry
validation. It adds no new configuration, migration or request replay.
