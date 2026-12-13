## Why

A full resend may include a client-side tool search followed by new tool calls. Removing the completed search and its declarations can make the retained conversation incomplete during safe recovery.

## What Changes

- Keep validated client tool search pairs in a fresh replay and remove upstream item identifiers.
- Validate call order, client execution, declarations and scoped state before relocation.
- Retain existing owner and completeness checks. An isolated tool search cannot prove the prior turn is complete.

## Impact

Only the account-neutral Responses projection and its tests change. No permission to replay hosted tools or transfer private references.

## References

- [Soju06/codex-lb#1952](https://github.com/Soju06/codex-lb/pull/1952)
