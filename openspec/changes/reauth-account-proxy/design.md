## Context

OAuth flows already persist the intended local account ID. The resolver already applies binding and strictness rules for each account.

## Decisions

Use the stored account target at each token exchange and device-code request. For enrollment without a target, retain the active-binding check and bootstrap scope.

The resolver checks an active account binding before the default pool. Keep the same strict fallback for both scopes so a missing binding cannot silently enable direct egress. Verify that the local row still exists at each step because a flow may outlive its account. A row awaiting background deletion remains eligible for credential replacement under the account-deletion contract. The seat check still runs before replacing credentials.

Bind OAuth timestamps and cleanup cutoffs as timezone-aware UTC. The service represents naive datetimes as UTC, but asyncpg interprets naive values for PostgreSQL timestamp-with-time-zone columns in the client machine's time zone. Normalize explicit offsets to UTC before SQLite drops the offset. Existing rows are left untouched because their writer's time zone is unknown.

## Attribution

Adapted from [Frozen811/codex-lb@deed76ba](https://github.com/Frozen811/codex-lb/commit/deed76ba) by Frozen811. This change carries over the OAuth routing portion of that commit.
