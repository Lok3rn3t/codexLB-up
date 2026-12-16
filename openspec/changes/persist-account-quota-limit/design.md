## Context

The target fork tracks effective standard quota in its account selection state and separately identifies requests backed by an additional quota pool.

## Decisions

Store the ceiling on the account row and propagate updates through the existing account selection invalidation. Evaluate the threshold before collecting any transient backoff fallback. Reuse normal standard-quota bypass and maintain the existing routing errors.

For example, with a ceiling of 75%, observed standard usage at 75% removes the account from ordinary selection. Clearing the setting restores ordinary routing eligibility.

The migration uses timestamp slot `20261216_010000` and follows the current release head. If the [independent per-window reserves change](https://github.com/Lok3rn3t/codexLB-up/pull/57) lands first, rebase this revision onto its migration head. If this change lands first, the reserves change needs to follow this revision. The chosen sequence must retain one Alembic head.

## Attribution

Adapted from [@Frozen811's account quota restriction](https://github.com/Frozen811/codex-lb/commit/cf0455a1) and [Olivia Jackson's persistence follow-up](https://github.com/Frozen811/codex-lb/commit/664c8b98). Requested by [@hyoretsu in Soju06/codex-lb#631](https://github.com/Soju06/codex-lb/issues/631).
