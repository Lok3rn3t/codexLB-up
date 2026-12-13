## Why

When a subscription route and a custom source use the same model slug, an operator needs to know which upstream handled each request. A missing account currently looks like an unassigned request even for an external source.

## What Changes

- Expose an operations-only upstream filter on the request log when external sources are present or selected.
- Preserve source IDs in the URL, reset pagination when they change and combine them with tier and status filters.
- Present source names, disambiguate duplicates and show retained IDs after source removal. Clear invisible restrictions for users without operations access.

## Impact

Dashboard presentation and queries for the request log API from #37. No provider requests, configuration or schema changes.

## References

- [Soju06/codex-lb#2708](https://github.com/Soju06/codex-lb/pull/2708)
