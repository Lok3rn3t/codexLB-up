## Why

The Images translator accepts negative token counts and truncates fractional values. A limited batch can mistake malformed provider usage for a confirmed charge, and non-finite values can interrupt settlement.

## What Changes

- Treat malformed image token counts as missing throughout translation and settlement.
- Preserve valid components of partial usage, including explicit zero counts.
- Stop a limited batch before another operation when a required count is invalid.

## Capabilities

### Modified Capabilities

- `images-api-compat` validates token counts before using them in responses or quota accounting.

## Impact

The change affects the shared Images translator and its tests. Limits, pricing, storage and request formats stay unchanged.
