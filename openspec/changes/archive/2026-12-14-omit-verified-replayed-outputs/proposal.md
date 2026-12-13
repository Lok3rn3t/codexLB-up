## Why

A full resend can repeat the previous assistant message or tool call even after the proxy adds a previous response ID. The provider has already retained these items on the selected response.

## What Changes

- Store a bounded sequence of fingerprints for outputs of the last completed response in each live session.
- Trim only a verified prefix after the existing full-input prefix and owner checks. Preserve tool results and fresh input.
- Keep original input for safe recovery and later turns. Forget stale evidence across resets and retries.

## Impact

The HTTP bridge and direct Responses WebSocket share this logic. No prompt storage, changes to authorization or new retry eligibility.

## References

- [Soju06/codex-lb#2819](https://github.com/Soju06/codex-lb/pull/2819)
