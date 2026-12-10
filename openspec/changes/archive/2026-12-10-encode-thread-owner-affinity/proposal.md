# Proposal

## Why

Canonical thread-selection keys begin with a line feed and cannot travel as raw owner-forward HTTP headers.

## What Changes

Encode only the exact canonical thread-key shape in a dedicated padded URL-safe Base64 header. Sign the decoded key, reject conflicting or malformed metadata, and preserve existing plain-header behavior for other keys.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `sticky-session-operations`: Encoded canonical thread affinity.

## Impact

Focused backend correction and public-path regression tests. No schema migration or new setting. Adapted from [Soju06/codex-lb#2798](https://github.com/Soju06/codex-lb/pull/2798) by DeanOuY, reviewed head 81f152c9b1ebdf996704454472104cef7735c6e3. Fixes upstream issue #2655 in this fork.
