## Why

Targeted reauthentication uses the bootstrap outbound route. This can prevent reauthentication when the account belongs to a different proxy pool.

## What Changes

- Resolve browser code exchange and both device-code requests with the intended account's route.
- Keep bootstrap routing for ordinary OAuth enrollment.

## Capabilities

### New Capabilities

### Modified Capabilities

- `upstream-proxy-routing` gains account-scoped OAuth reauthentication.

## Impact

The OAuth handler supplies the validated target account to the existing route resolver.
