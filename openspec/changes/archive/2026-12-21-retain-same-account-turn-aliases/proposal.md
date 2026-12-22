## Why

Clearing a rejected HTTP bridge anchor removes the proxy-issued turn token even when the account stays the same. The next client request can then lose its account route.

## What Changes

- Retain only scoped, proxy-shaped turn-state aliases when a fenced continuity clear keeps its account.
- Keep clearing upstream response handles and all aliases on an account change. Keep stale writes and detached sessions fenced.

## Capabilities

### Modified Capabilities

- `responses-api-compat` — preserve local turn routing across a same-account continuity reset.

## Impact

Durable HTTP bridge repository and regression tests. No new schema or account failover authority.
