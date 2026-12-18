## Context

The target fork uses a compact-shaped request over the Responses endpoint. Its service tier, route and account are already resolved before the compact attempt.

## Decisions

Reuse the normalized model, tier, credentials and route for the fallback. Require an explicit success terminal, release the stream and retain the existing warmup accounting and health behavior.

## Attribution

Based on [@BrunoMarc's upstream report](https://github.com/Soju06/codex-lb/issues/1895), [@Frozen811's initial implementation](https://github.com/Frozen811/codex-lb/commit/cf0455a1), and [ext's completion and usage corrections in Frozen811/codex-lb@f987d08e](https://github.com/Frozen811/codex-lb/commit/f987d08e).

The compact and plain requests have separate dispatch points. Recheck the selected account’s reserve immediately before each call. A local refusal updates the warmup result without penalizing the provider.
