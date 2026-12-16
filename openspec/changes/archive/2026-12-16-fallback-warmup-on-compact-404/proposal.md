## Why

A 404 from the compact warmup contract can leave an eligible account without a started usage window even when plain Responses works.

## What Changes

- Attempt one minimal plain Responses warmup when the compact exchange returns 404.
- Require a completed stream, preserve observed usage and close the upstream stream.

## Capabilities

### New Capabilities

### Modified Capabilities

- `proxy-warmup` gains a plain Responses fallback for a missing compact capability.

## Impact

The warmup route retains its result and accounting schema.

## Account reserve integration

Recheck the local reserve before the plain Responses attempt. An intervening dashboard edit can make a previously eligible account unavailable.
