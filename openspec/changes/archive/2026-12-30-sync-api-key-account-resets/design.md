## Context

API-key reservations are tied to the limit row's reset deadline. Account quota observations already carry an upstream reset deadline, duration and usage percentage. The existing limit-warmup confirmation predicate distinguishes new windows from timestamp jitter.

## Decisions

- Reuse the confirmed-reset predicate for standard persisted account observations, including live stream updates and polled snapshots. Match rules by duration. Keep the existing timer as a fallback whenever account evidence is missing.
- Store the opt-in on the key and an observation boundary on each synchronized limit. Initialize the boundary at activation or reassignment, and advance it to the confirmed provider window start. This guards updates against repeated or out-of-order observations and concurrent changes of assignment. A counter already in the new window retains its usage.
- Persist the observation and the guarded counter updates together. The transaction uses full commit durability if it changes counters. Existing reservation settlement compares the old reset deadline and therefore cannot charge or refund a superseded window.
- For example, an account's 5h deadline advances after a confirmed early reset. Its scoped key's 5h credit rule resets while the weekly credit rule continues accumulating. Rules for keys without the option keep their independent windows.

## Migration Plan

Add a default-false key column and a nullable per-limit boundary. Existing rows need no data conversion. Downgrade drops the new columns and retains current counters and deadlines.
