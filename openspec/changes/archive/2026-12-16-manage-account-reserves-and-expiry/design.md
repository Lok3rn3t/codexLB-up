## Context

An operator may share a subscription through the proxy while keeping some quota for direct use. Provider status, personal policy and short-lived routing preferences have different lifetimes. Account details need to explain each of them.

## Decisions

- Store one nullable calendar date and two integer percentages on each account. Defaults leave existing accounts unchanged. A partial PATCH changes only fields supplied by an account writer. The date is display metadata.
- Evaluate personal reserves against the normal five-hour and weekly measurements before selecting an account. The editor uses the same freshness rules, so a stale historical chart cannot promise usable capacity.
- Keep ownership evidence and the authorized pool separate from eligible accounts. A soft preference may move. A pinned continuation keeps its owner even when no request can be sent.
- Recheck protected accounts after admission and before a new turn on a reused connection. Publish reserve edits through the routing cache so detached snapshots see policy changes. A completed local refusal releases leases without penalizing provider health.
- Show observed blocks and reduced priority separately. Runtime deadlines come from the replica serving the dashboard. Model, scope and ownership decisions remain request-specific.

## Risks and rollout

Migrate the database before starting the updated application. Older replicas do not enforce reserves. Finish the rollout before relying on them. A reserve is evaluated from measurements, so lagging reports and concurrent requests can cross the threshold. A downgrade removes the settings and leaves existing account identities intact.
