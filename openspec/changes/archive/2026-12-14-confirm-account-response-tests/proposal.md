## Why

Force Probe can refresh usage without proving that an account finishes a model response. Operators need to see the difference between a requested speed and a speed the provider actually reported before using the account.

## What Changes

- Add a separate Test response action to active account details with a quota warning and explicit Run test confirmation.
- Restrict choices to API-supported subscription models and separate standard, Fast and Ultrafast speeds. Keep Force Probe intact.
- Show completion, HTTP status, requested and observed speed, and measured times. Discard stale results when the selection changes or the dialog closes.

## Impact

Dashboard only. Uses the account diagnostic endpoint from #35. No background tests, storage or additional account credentials.

## References

- [Soju06/codex-lb#2689](https://github.com/Soju06/codex-lb/pull/2689)
