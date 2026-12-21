## Context

[Soju06/codex-lb#2820](https://github.com/Soju06/codex-lb/pull/2820) documents a same-account retry that loses the turn token when a poisoned anchor is cleared.

## Decision

Read the existing account under the same writer section as the fenced update. Preserve only already registered, structurally valid local turn aliases on the same account. Clear all other aliases and all stored response evidence. Do not reconstruct ownership from an unregistered request token or relax account eligibility.

## Failure cases

A concurrent owner, response or turn-state change must not be overwritten. A different account must never receive an old account's alias. Match the coordinator's API key scope on the write and discard stray aliases from any other scope. Treat both a legacy retirement timestamp and a scoped retirement marker as abandonment. Verify the actual coordinator lookup with API-key isolation after the clear.
