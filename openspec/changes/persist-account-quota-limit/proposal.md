## Why

Operators need to reserve part of an upstream account's standard quota for traffic outside this pool.

## What Changes

- Add an optional persisted account quota ceiling to the account management API.
- Exclude accounts at the ceiling from standard quota selection, including error-backoff fallback.

## Capabilities

### New Capabilities

### Modified Capabilities

- `account-routing` gains a per-account standard quota ceiling.

## Impact

The accounts table gains a nullable percentage column. Existing accounts keep their current behavior. No dashboard navigation or credential export changes are required.
