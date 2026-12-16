## Context

Each underlying Responses tool invocation produces one image and the existing single-image pipeline accounts for its own usage.

## Decisions

Dispatch one image at a time through the standard single-image pipeline. Preserve normal validation and quota enforcement for each operation. Stop returning outputs on a failing subrequest, while prior successful operations retain their recorded accounting.

Wait for the normal finite reservation transaction, including database retries. A slow credit commit may still succeed. A definitive failure returns an error and releases the hold without scheduling a later charge. Cancelling the HTTP caller does not cancel a pending transaction. If the provider omits usage for a limited key, a released hold cannot confirm a charge and the batch stops.

The provider reports input and output tokens separately. Settle the available counts once, then check whether both were reported before continuing a limited batch. An explicit zero is a count. A missing count leaves the charge unconfirmed even if the database committed the known amount. Single-image requests and keys with no applicable limits keep their existing behavior.

For a failed or incomplete batch operation, retain image usage from its terminal event while preserving the original error. A later event cannot replace an earlier completed operation's counts.

## Attribution

Adapted from [@Frozen811's multiple-image support](https://github.com/Frozen811/codex-lb/commit/cf0455a1) and [partial-failure settlement](https://github.com/Frozen811/codex-lb/commit/deed76ba). The underlying Images API was introduced in [Soju06/codex-lb#498](https://github.com/Soju06/codex-lb/pull/498).
