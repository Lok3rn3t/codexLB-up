## Why

Manual and scheduled automation pings call the compact client directly. A job can spend capacity that an operator has reserved on an account, including when the operator changes the reserve after the cycle starts.

## What Changes

- Check each selected account's current personal reserve immediately before dispatch.
- Show a local refusal on a blocked slot without spending another account's quota for that slot.
- Skip protected fallback candidates after a genuine upstream failure.

## Capabilities

### Modified Capabilities

- `automations` enforces the same reserve rules as other warmups.

## Impact

The change affects the automation runner and its tests. It requires no new dashboard setting, API field or migration.
