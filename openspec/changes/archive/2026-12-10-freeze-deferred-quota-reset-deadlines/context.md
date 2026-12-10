# Deferred quota reset deadlines

Deferred keyed account-health writes can re-anchor relative reset hints at settlement time and extend or resurrect the upstream hold.

A 3600-second reset received at T and applied at T+600 still expires at T+3600. Elapsed or invalid hints use the existing metadata-free fallback; a future deadline cannot be extended by accumulated fallback backoff.

## Attribution

Adapted from [Soju06/codex-lb#2728](https://github.com/Soju06/codex-lb/pull/2728) by Kiva007, reviewed head 9aa2931bc62bfae5c00fc5f37cffbc67b1f8c9d2.

The MIT-licensed upstream implementation was reviewed and adapted to this fork. Existing license notices remain. Local candidate validation included 2,509 ordinary bridge/proxy tests, a 410-test bridge/release/balancer selection, and focused public-route checks; counts overlap. Each PR must additionally pass its own current-head CI before merge.
