## Context

Adapt the bounded-reader regression from [Soju06/codex-lb#2896](https://github.com/Soju06/codex-lb/pull/2896) to this fork's existing heartbeat deadline and parsed-event classifier.

## Goals / Non-Goals

Keep a single upstream read outstanding. Keep buffered data in order and keep cancellation prompt. Preserve source timeouts, the existing comment deadline and post-terminal behavior.

## Decisions

Yield once to the scheduled pull within the existing deadline. The shared waiter already handles completed tasks without extra callbacks. On exit cancel only a pending read, then retrieve either outcome before closing the iterator.

## Risks / Trade-offs

A cancellation can coincide with a failed pull. Check both prompt closure and exception consumption. Retain the bounded queue to detect regressions in producer/consumer scheduling.
