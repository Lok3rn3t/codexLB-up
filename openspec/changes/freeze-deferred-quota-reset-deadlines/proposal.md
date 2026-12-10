# Proposal

## Why

Deferred keyed account-health writes can re-anchor relative reset hints at settlement time and extend or resurrect the upstream hold.

## What Changes

Freeze valid numeric and message-only reset hints at event receipt before lock waits. Preserve settlement-before-health ordering. Bound hints with the existing horizon and cap the local fallback cooldown at a valid frozen reset.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `account-routing`: Deferred quota reset deadlines.

## Impact

Focused backend correction and public-path regression tests. No schema migration or new setting. Adapted from [Soju06/codex-lb#2728](https://github.com/Soju06/codex-lb/pull/2728) by Kiva007, reviewed head 9aa2931bc62bfae5c00fc5f37cffbc67b1f8c9d2.
