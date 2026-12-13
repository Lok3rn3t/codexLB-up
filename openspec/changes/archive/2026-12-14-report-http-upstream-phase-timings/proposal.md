## Why

Operators can see the wait before the first WebSocket event and response creation. Direct HTTP streams currently leave those columns empty, so a slow connection looks the same as slow generation.

## What Changes

- Measure the first upstream JSON event and response.created independently on direct Responses streams.
- Use the current admitted attempt as the clock origin. Exclude local errors, synthesized failures and keepalives, including rewritten frames.
- Preserve stream forwarding, first-token detection, accounting and the existing request-log schema.

## Impact

Direct streaming path, SSE block metadata and operator guidance. No additional network calls or stored response contents.

## References

- [Soju06/codex-lb#2112](https://github.com/Soju06/codex-lb/pull/2112)
