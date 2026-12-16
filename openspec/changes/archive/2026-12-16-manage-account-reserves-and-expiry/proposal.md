## Why

Operators need to protect quota for personal use, see why an account is unavailable and sort by an optional manually recorded subscription date. Adapt the ideas from Soju06/codex-lb#1528, #2736, #1708, #2829 and #2811 to the fork's routing and migration graph.

## What changes

- Add one reversible migration and authenticated dashboard updates for a date-only value and independent reserve percentages.
- Use a shared quota check for selection, pinned turns, fallbacks and warm-up with no default change.
- Expose routing reasons separately from account status and explain sticky routing and used versus remaining percentages.
- Build the date and reserve editor, date sorting and a visible account list scrollbar.
- Verify boundaries, usage freshness, migration round trips, owner continuity, read-only views and browser layouts.

## Impact

- `database-migrations`
- `account-routing`
- `proxy-warmup`
- `frontend-architecture`
