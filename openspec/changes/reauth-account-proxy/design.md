## Context

OAuth flows already persist the intended local account ID. The resolver already applies binding and strictness rules for each account.

## Decisions

Use the stored account target at each token exchange and device-code request. For enrollment without a target, retain the active-binding check and bootstrap scope.

## Attribution

Adapted from [Frozen811/codex-lb@deed76ba](https://github.com/Frozen811/codex-lb/commit/deed76ba) by Frozen811. This change carries over the OAuth routing portion of that commit.
