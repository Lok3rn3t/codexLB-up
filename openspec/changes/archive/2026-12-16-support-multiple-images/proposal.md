## Why

The Images API rejects multiple output images even though it can generate the requested outputs with repeated existing single-image operations.

## What Changes

- Support 1 to 10 outputs on non-streaming image generation and edit requests.
- Account for each dispatched image independently and return aggregated results in order.
- Stop a limited batch if either token count is missing, while retaining the usage the provider reported.

## Capabilities

### New Capabilities

### Modified Capabilities

- `images-api-compat` gains bounded non-streaming image batching.

## Impact

The public image-generation and edit endpoints accept a bounded batch count.
