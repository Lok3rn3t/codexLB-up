## Context

Each underlying Responses tool invocation produces one image and the existing single-image pipeline accounts for its own usage.

## Decisions

Dispatch one image at a time through the standard single-image pipeline. Preserve normal validation and quota enforcement for each operation. Stop returning outputs on a failing subrequest, while prior successful operations retain their recorded accounting.

## Attribution

Adapted from [@Frozen811's multiple-image support](https://github.com/Frozen811/codex-lb/commit/cf0455a1) and [partial-failure settlement](https://github.com/Frozen811/codex-lb/commit/deed76ba). The underlying Images API was introduced in [Soju06/codex-lb#498](https://github.com/Soju06/codex-lb/pull/498).
