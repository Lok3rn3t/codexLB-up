## Why

An interrupted HTTP bridge submission can lose local capacity if releasing the account lease raises or is cancelled. An admission permit or a held response-create semaphore then stays unavailable to later requests. A cancellation while waiting on the pending lock can also interrupt queue bookkeeping.

## What changes

- Complete independent cleanup steps before surfacing the first release failure or deferred cancellation.
- Return only this submission's unused probe. Preserve the send-attempt fence and the existing durable rollback policy.
- Cover interruptions during lock acquisition, rollback, lease release and retirement. Adapt [Soju06/codex-lb#2853](https://github.com/Soju06/codex-lb/pull/2853) to the fork's timestamp-based probe ownership.

## Impact

Only failed or interrupted submissions and the shared response-create release path change. No new retry policy, API, configuration or schema.
