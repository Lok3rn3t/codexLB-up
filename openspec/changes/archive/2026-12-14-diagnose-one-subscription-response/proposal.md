## Why

Force Probe intentionally returns after the HTTP headers and refreshes usage. Operators need a separate way to tell whether a single account can finish a short response and whether its provider confirms the requested speed.

## What Changes

- Add an explicit account-write action for one bounded HTTP Responses stream. Require consent to quota use, fix the prompt, disable storage and tools and reject inactive accounts and prohibited speeds.
- Report a small result containing only the outcome, observed HTTP status, timing and requested and confirmed tier names. Never expose generated text, provider errors, account credentials or raw events through the result or audit details.
- Use the configured account route, suppress conversation archiving and live usage ingestion for this request and preserve the separate Force Probe contract.

## Impact

Accounts API and the HTTP streaming client. No schedule, automatic probes, model-source selection, transfer to another account, new database fields or configuration.

## References

- [Soju06/codex-lb#2689](https://github.com/Soju06/codex-lb/pull/2689)
