## Why

A valid WebSocket message can exceed the native helper's line limit after JSON escaping. One oversized line can stop the shared reader and interrupt other sockets.

## What Changes

- Negotiate bounded WebSocket event fragments and require the capability in the Python adapter.
- Split opaque text on UTF-8 boundaries and binary data before base64 encoding. Reassemble by socket under the configured message size.
- Keep a single receive credit per complete message. Preserve send acknowledgements, local closure, cancellation and legacy helper negotiation.

## Impact

The native helper and Python package ship together. The wire protocol remains v1. No change to the upstream message limit, public routes or database.

## References

- [Soju06/codex-lb#2782](https://github.com/Soju06/codex-lb/pull/2782)
