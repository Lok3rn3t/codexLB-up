## Why

A request for Fast may receive default, or the upstream may never return a service tier. The table falls back to a local service tier in both cases and operators have to open rows individually to tell them apart.

## What Changes

- Use only the actual tier as the returned value when the request specifies a tier. Preserve the historical label on rows without a requested tier.
- Filter the complete request history by matched, different or unconfirmed service tiers. Keep pagination, cost totals, filter options, cached counts and URL state consistent.
- Show existing queue, first upstream event, response creation and first token measurements in request details.

## Impact

Dashboard, request-log list and filter options. Read-only and zero-configuration. The filter makes no inference about provider billing and never changes routing.
