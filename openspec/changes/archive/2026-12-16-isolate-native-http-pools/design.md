## Context

The native HTTP worker owns a reqwest client pool. The Python proxy knows the selected local account before dispatch.

## Decisions

Keep the existing proxy and HTTP configuration partition keys. Add the account identity for direct Responses traffic and preserve reuse within an account. Keep the optional wire field compatible with older request producers.

Quota planner probes and automation compact pings carry the local account ID independently of the ChatGPT account header. Both use the account route resolver. Only an explicitly permitted direct result enables direct egress. The planner records credential-safe route details and skips the post-probe usage refresh if route resolution blocks dispatch. An existing API key reservation then follows the zero-usage failure path.

The socket idle timeout does not remove cached clients. A worker retains up to 256 clients across all key combinations, enough for both decoding policies on 128 accounts with one route and timeout each. Successful lookups refresh recency. On a full cache, build the replacement before evicting the least recently used entry. Each dispatched request holds a clone, so eviction only affects future lookups.

## Attribution

Based on [@Frozen811's account pool key in Frozen811/codex-lb@cf0455a1](https://github.com/Frozen811/codex-lb/commit/cf0455a1). The upstream failure is reported by [@uneasymusings in Soju06/codex-lb#2471](https://github.com/Soju06/codex-lb/issues/2471).
