## Context

The old version check assumed that every Python release from 3.14 would
leave an extra cleanup callback on a pending inner task. The behavior
changed within the minor series. The common purpose of the two tests is to
detect stale callbacks during release after cancellation of a stream.

## Decisions

Probe a fresh inner future, cancel a real shield and let the event loop run
its cancellation callback. Count raw pending callbacks independently of the
scheduler's name-based classifier. The probe must leave no pending work.
Treat an unexpected shape as a failed calibration.

Run the real re-shielding schedule on each interpreter. Also add an explicit
abandoned cleanup callback at the simulated lease release so the assertion
that rejects the leak runs even when the interpreter cleans up correctly.
This avoids relying on version cutoffs or a skip.

## Validation

Reproduce the failure on the tag. Check real cancellation, injected leakage
and the production-shaped lifecycle schedules on CPython 3.13 and 3.14.
Keep the existing strict expected failure for redundant settlement calls.
