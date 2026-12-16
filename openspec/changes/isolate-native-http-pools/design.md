## Context

The native HTTP worker owns a reqwest client pool. The Python proxy knows the selected local account before dispatch.

## Decisions

Keep the existing proxy and HTTP configuration partition keys. Add the account identity for direct Responses traffic and preserve reuse within an account. Keep the optional wire field compatible with older request producers.

## Attribution

Based on [@Frozen811's account pool key in Frozen811/codex-lb@cf0455a1](https://github.com/Frozen811/codex-lb/commit/cf0455a1). The upstream failure is reported by [@uneasymusings in Soju06/codex-lb#2471](https://github.com/Soju06/codex-lb/issues/2471).
