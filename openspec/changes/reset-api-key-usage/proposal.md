## Why

Operators can explicitly reset API-key limit usage through the existing API. The dashboard needs the same operation so operators can reset usage while clients keep their credentials.

## What Changes

- Add a confirmed usage reset for one API key or a selection of keys with limits.
- Refresh the affected views after reset and identify individual failures for retry.

## Capabilities

### New Capabilities

### Modified Capabilities

- `api-keys` gains dashboard controls for the existing reset operation.

## Impact

The API Keys settings table and its query cache change. The existing administrative PATCH request handles each reset.
