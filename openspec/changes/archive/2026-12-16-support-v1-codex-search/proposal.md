## Why

Codex clients using a /v1 base URL receive 405 on standalone search. Support the route discussed in Soju06/codex-lb#2128 on both public prefixes.

## What changes

- Route canonical and trailing-slash search variants through the existing authenticated control handler.
- Verify the body, media type, query, status and authorization on the public paths.

## Impact

- `responses-api-compat`
