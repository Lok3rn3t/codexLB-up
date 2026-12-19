# Use OpenCode's default transport and label proxy models

## Why

The example forces HTTP and gives proxy entries the same display names as
built-in models. Users need to recognize their configured models in the picker.

## What Changes

Let OpenCode choose the Responses transport. Add `LB` to the display names
in the guide and download. Keep the proxy URL, model IDs, credentials and
Persistent variant unchanged.

## Capabilities

### Modified Capabilities

- `user-documentation` covers the OpenCode example and picker labels.

## Impact

Only the guide, example and their checks change. No proxy or release changes.
