## Why

Digest and signed authorization headers can carry credentials after a comma or an ampersand. A shorter masking pass can leave those parameters in warnings and tracebacks.

## What Changes

- Mask the full current line for unrecognized and malformed authorization schemes in warning and error records.
- Preserve known field boundaries for valid Basic and Bearer tokens and structured values.
- Protect earlier redaction results from ambiguous second passes without trusting a placeholder embedded in input.

## Impact

Runtime log formatting only. No new event collection, outbound telemetry or persisted data.

## References

- [Soju06/codex-lb#2550](https://github.com/Soju06/codex-lb/pull/2550)
