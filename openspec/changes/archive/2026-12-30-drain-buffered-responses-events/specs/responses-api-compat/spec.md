## ADDED Requirements

### Requirement: Heartbeats keep pace with ready response events

When a reader provides one buffered event per event-loop turn and the downstream consumer drains immediately, the SSE keepalive wrapper MUST preserve event order without filling a bounded queue with a growing backlog. A cancellation MUST settle the single outstanding read and consume any exception before closing the iterator. Existing idle and terminal behavior MUST remain intact.

#### Scenario: A ready reader sends a burst

- **WHEN** a reader sends 256 events into a queue of depth 32, yielding once per event, and a consumer reads immediately
- **THEN** every event reaches the consumer once and in order without queue overflow or extra heartbeats

#### Scenario: A pull fails as its consumer is cancelled

- **WHEN** cancellation reaches a consumer after the outstanding read fails but before a waiter observes the failure
- **THEN** the wrapper retrieves the read exception and closes the source without masking cancellation
