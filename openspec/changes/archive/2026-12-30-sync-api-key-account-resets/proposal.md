## Why

An API key with a single assigned account can exhaust its local limit even after that account receives a new quota window. Operators need an opt-in way to replenish the key when the account quota resets.

## What Changes

- Add an optional per-key account reset synchronization policy, available for exactly one explicitly assigned account.
- Reset matching API-key counters when the assigned account has a confirmed new quota window, including early upstream resets.
- Preserve independent limits for other window durations and the existing manual reset controls.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `api-keys`: Optional account-bound counter reset policy.

## Impact

API key dashboard forms and management contracts, API-key counters, standard account usage persistence, database migration, and regression coverage.
