# Validate nested Codex input before the Windows serializer fails

## Why

On Windows, a valid-looking request could raise a serialization error after
admission, including during construction of the upstream request. Nine
existing boundary checks reproduced this on the release tag.

## What Changes

Use the existing validation path with a Windows-specific depth budget.
Retain the current Linux budget and the field-specific error envelope.

## Capabilities

### Modified Capabilities

- `responses-api-compat` covers validation of passthrough JSON.

## Impact

The change affects deeply nested Windows requests before dispatch. No
configuration or schema migration is required.
