# Use the existing Max variant in OpenCode

## Why

The extra GPT-6.3 Astra Max entry duplicates the base model's Max variant.
Both send the same model ID and fixed reasoning effort.

## What Changes

Remove the redundant Max alias from the guide and download. Retain the five
fixed effort variants, the dedicated Astra Persistent profile and its
`disabled` request value. Explain the Responses adapter used by the example.

## Capabilities

### Modified Capabilities

- `user-documentation` defines the model list and the adapter for the OpenCode example.

## Impact

Only the public example, guide, specification and regression test change.
Existing proxy clients keep the same API.
