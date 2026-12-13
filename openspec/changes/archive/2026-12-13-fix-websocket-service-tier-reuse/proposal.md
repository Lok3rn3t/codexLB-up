## Why

A direct Responses WebSocket can keep sending independent requests to the
first account even when the catalog excludes it from a later request's tier.
After a transparent retry, the replacement response can also inherit a tier
reported only by the failed attempt. This affects request logs and pricing.

## What Changes

- Check catalog support before reusing an upstream socket for an independent
  request with a specific tier. Preserve account ownership and pending work.
- Scope upstream tier observations to one attempt on direct and bridged
  Responses WebSockets. Preserve the original requested tier across retries.

## Impact

The change affects Responses routing and settlement. It keeps existing Fast
alias handling, operator policy, response schemas and database columns.
