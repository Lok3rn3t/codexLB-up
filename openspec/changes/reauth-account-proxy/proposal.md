## Why

Targeted reauthentication uses the bootstrap outbound route. This can prevent reauthentication when the account belongs to a different proxy pool.

On a replica outside UTC, PostgreSQL can also receive an incorrect flow deadline. This can make a valid callback look expired or extend the flow beyond its intended lifetime.

## What Changes

- Resolve browser code exchange and both device-code requests with the intended account's route.
- Keep bootstrap routing for ordinary OAuth enrollment.
- Reject missing targets before starting a flow and recheck the target before each provider call.
- Preserve the default-pool requirement when a target has no binding and another account has one.
- Store OAuth timestamps and compare deadlines in UTC on every replica.

## Capabilities

### New Capabilities

### Modified Capabilities

- `upstream-proxy-routing` gains account-scoped OAuth reauthentication.
- `outbound-http-clients` gives the target account's active binding precedence over the OAuth default pool.
- `replica-operations` defines how OAuth deadlines behave across time zones.

## Impact

The OAuth handler supplies the validated target account to the existing route resolver. The OAuth repository uses the existing timestamp columns without a schema change.
