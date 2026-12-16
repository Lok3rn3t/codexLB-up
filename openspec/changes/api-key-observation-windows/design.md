## Context

The existing request-log queries already take start and end times. The detail panel loads totals and chart data separately.

## Decisions

Use a bounded day parameter and include it in both query keys. Use existing aggregation and preserve the original fixed seven-day URL as a compatibility alias. Keep data-retention behavior and visibility permissions.

The hourly usage rollup retains the key, account, deletion marker, request count, token measures and cost. Use the same completed hours as the trend query and read only the remaining time ranges from request logs in a single SQL statement. The existing retention job stays unchanged. For example, a 30-day view can include a complete hour from 20 days ago even if only seven days of request logs remain. A pruned partial hour cannot be reconstructed. Both views omit unavailable partial data.

## Attribution

Based on [@sharenla's request in Soju06/codex-lb#1080](https://github.com/Soju06/codex-lb/issues/1080) and [Olivia Jackson's implementation in Frozen811/codex-lb@664c8b98](https://github.com/Frozen811/codex-lb/commit/664c8b98).
