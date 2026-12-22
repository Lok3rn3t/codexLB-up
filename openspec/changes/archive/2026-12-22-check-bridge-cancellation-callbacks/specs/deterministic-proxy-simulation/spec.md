## MODIFIED Requirements

### Requirement: Bridge turn lifecycle schedule checking proves exactly-once settlement

The simulation MUST run at least 200 seeded schedules against production
bridge settlement by default. Each schedule MUST check a single terminal
outcome, effective reservation settlement, lease release, task ownership
and cleanup. Failed schedules MUST identify their seed and latency profile.
The checker MUST reject each deliberately planted defect by its specific
invariant, including abandoned shield callbacks on every tested runtime.

#### Scenario: Production handlers run on concurrent virtual schedules

- **WHEN** a seeded schedule starts an admission wait, an upstream terminal,
  a downstream cancellation, an in-flight settlement cancellation and a retry
- **THEN** concurrent scheduler tasks use seeded virtual wake-up deadlines
  so events sharing a deadline interleave at their await points
- **AND** the upstream text handler, detach backstop and pre-created retry
  use production settlement code with only the repository boundaries recorded
- **AND** the checker exercises uniform latencies, slower reservation writes
  and slower account lease releases
- **AND** every task spawned by the turn belongs to the scheduler

#### Scenario: The repository records each effective settlement

- **WHEN** the finalizer starts a reservation write
- **THEN** the scheduler owns the detached write and it survives cancellation
  of the caller as in `_settle_stream_api_key_usage`
- **AND** a per-reservation `status == "reserved"` compare-and-set records the
  first completed write as effective and all later writes as redundant
- **AND** each snapshot reports redundant writes and the checker rejects an
  abort-path write after finalizer settlement

#### Scenario: Dependency changes remain visible

- **WHEN** the harness exposes a defect in a pinned dependency
- **THEN** a minimal reproduction and the affected bridge seeds run as
  strict expected failures conditioned on the dependency version
- **AND** a change in that behavior becomes visible on the next run

#### Scenario: Seeded schedules preserve terminal and release invariants

- **WHEN** the bridge lifecycle checker runs its default schedule set
- **THEN** at least 200 deterministic schedules are exercised
- **AND** every schedule contains all five lifecycle events
- **AND** every accepted schedule settles the API-key reservation through
  exactly one production path (one effective compare-and-set flip), under
  every modelled write-latency profile
- **AND** no abort-path write lands on a reservation the finalizer already
  settled
- **AND** every lease category is released exactly once and ownership converges
  (the request left pending ownership, no settlement claim is left behind,
  every create owner is cleared)
- **AND** every queued admission waiter is admitted
- **AND** every scheduler-owned task has finished and none carries an abandoned
  shield callback

#### Scenario: Real cancellation lands inside production settlement

- **WHEN** a schedule cancels the terminal bookkeeping task after the production
  claim took the request out of pending ownership
- **THEN** production settles the request through the shielded abort path,
  finishes the deferred release it was in, or leaves an already transferred
  settlement alone
- **AND** the coverage test shows the default schedule set exercises the
  finalizer, detach and abort settlement paths and delivers that cancellation
  inside settlement in at least a quarter of the schedules, landing before the
  settlement, inside a reservation write and after the settlement transfer
- **AND** a real task cancellation reaches each window at seeded virtual
  offsets, including the account lease release, with coverage assertions
  for each window

#### Scenario: Known production redundancy is pinned, not hidden

- **WHEN** a schedule's detach backstop reads the reservation after the
  terminal path already settled it and issues a second release call
- **THEN** the checker records the call as redundant (the modelled
  compare-and-set makes it a no-op) and the schedule still settles exactly once
- **AND** a strict known-failing test asserts that no schedule issues a
  redundant release, so a production change that removes the redundancy is
  reported as an unexpected pass

#### Scenario: Pinned dependency defect is reported as known-failing

- **WHEN** the pinned anyio's asyncio `Lock.release` leaves a cancelled waiter
  queued and a production-turn seed wedges `pending_lock` after the injected
  reader cancellation
- **THEN** a minimal reproduction and the affected seeds fail as strict
  expected failures conditioned on `anyio < 4.14`
- **AND** the default schedule set stays free of those seeds

#### Scenario: Production-shaped canaries are caught

- **WHEN** the same checker runs against a service whose detach releases the
  response-create admission it does not own, whose abort path never settles a
  claimed request, whose reservation release silently does nothing, whose
  post-settlement retry reacquires ownership, or whose lease release leaves a
  shield cleanup callback on a pending task
- **THEN** the checker fails each planted implementation by the invariant it
  violates

#### Scenario: Cancellation cleanup on the active event loop

- **WHEN** the test cancels a shield while the inner future stays pending
- **THEN** it measures leftover callbacks independently of the classifier
- **AND** repeating that operation on a pending lease release triggers the
  abandoned callback invariant exactly when cleanup leaves a callback
- **AND** a live shield and unrelated completion handlers count as zero
- **AND** a deliberately abandoned cleanup callback always violates the
  invariant, including on runtimes that fully clean up real cancellations
