## Why

A subscription account and an external model source can serve the same model. Operators need to narrow retained request history by source before comparing requested and reported speeds.

## What Changes

- Accept repeated upstream IDs on request log and filter option queries. Match any selected ID, including the subscription pool sentinel, and intersect with existing filters.
- Keep visible source choices independent of their own selection. Include only the ID and current name and kind. Label removed sources by their historical ID. Restrict this additional inventory and filtering to operations administrators.
- Index live source IDs so unfiltered option probes can skip deleted history. Count filtered pages from raw rows because demand rollups lack a source dimension.

## Impact

Request logs API and a reversible index migration after the credit counter upgrade. No changes to source selection, upstream traffic or retention.

## References

- [Soju06/codex-lb#2708](https://github.com/Soju06/codex-lb/pull/2708)
