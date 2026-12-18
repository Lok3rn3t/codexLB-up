## Why

Operators can reset limit usage without rotating a key through the existing PATCH endpoint. Expose this deliberately in the dashboard for individual keys and selections. Based on Soju06/codex-lb#2492.

## What changes

- Add confirmation, single-key and selected-key reset actions scoped to keys with limits.
- Refresh counters, surface partial errors, and verify permissions, cancellation and credential preservation.
- Recheck the selection at confirmation and stop queued work when write access is lost.

## Impact

- `api-keys`
