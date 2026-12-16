## Why

The dashboard can send real Responses traffic through two diagnostic paths that choose accounts outside the load balancer. Confirming a test should respect an operator's quota reserve.

## What Changes

- Remove blocked accounts from cache isolation plans and runs.
- Recheck the reserve after resolving the route for each diagnostic send. Keep local policy errors separate from provider failures.

## Capabilities

### Modified Capabilities

- `account-routing`

## Impact

The account test uses the existing dashboard conflict response. Cache probes report a local error when the reserve changes during a run. No new settings or schema changes are needed.
