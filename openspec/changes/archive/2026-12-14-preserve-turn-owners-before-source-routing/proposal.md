## Why

A model can be served by both a subscription and an external source. A continuation with only an x-codex-turn-state marker could reach the external source before the proxy checked who owned the turn. A disabled source could also mask a valid continuation.

## What Changes

- Check API-key-scoped turn and response ownership before dispatching an eligible HTTP source or returning a disabled-source error.
- Apply the existing WebSocket source guard after resolving owner conflicts, including during reuse and reconnection.
- Preserve normal source lookup for first turns, unregistered synthetic markers and opaque response IDs without an account owner.

## Impact

Responses on both HTTP surfaces and WebSockets. No new stored owner data, account grants or outbound headers.

## References

- [Soju06/codex-lb#1905](https://github.com/Soju06/codex-lb/pull/1905)
