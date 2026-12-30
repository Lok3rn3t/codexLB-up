## Context

Synchronous FastAPI dependencies can run on different worker threads. Both workers can observe an empty application state before a constructor returns. A request can then finish on a proxy whose history and session registry the application has lost.

## Goals / Non-Goals

Preserve one service per application and retain key isolation. Cross-process recovery, persistence and replay eligibility stay unchanged.

## Decisions

Check for an existing service before taking a process-local initialization lock. Check the same application again inside the lock and publish only after construction succeeds. The synchronous constructor does not await a coroutine. Keep request processing, database operations and network calls outside this critical section.

Creating a service eagerly would also affect unused applications and move configuration errors into startup. Making the dependencies async would move synchronous initialization onto the event loop and leave direct synchronous callers unprotected.

## Risks / Trade-offs

Two cold applications in one process may briefly wait for each other. Ready applications require no lock. Constructor failures release the lock and leave the next attempt free to retry. The existing application shutdown path owns the resulting service.
