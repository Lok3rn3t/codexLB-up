## Context

A cache probe can issue several paid requests on one account. A preview can be stale by the time a request starts.

## Decisions

Use the shared reserve calculation for the preview, reading protected accounts in batches. Use the dispatch guard for each individual call after route resolution. A fresh usage reading below the threshold or clearing the relevant reserve restores eligibility.

## Risks

A provider can report quota changes late. A local guard cannot recover quota already consumed by an in-flight request.
