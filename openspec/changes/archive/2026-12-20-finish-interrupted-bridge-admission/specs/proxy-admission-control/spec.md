## ADDED Requirements

### Requirement: Interrupted bridge submissions finish independent cleanup

The proxy MUST finish detaching an interrupted HTTP bridge submission under the pending lock and attempt each applicable pre-dispatch rollback, admission release and session cleanup even if another step fails or is cancelled. It MUST return only a held create permit and only its own unattempted probe. A release failure MUST take precedence over deferred cancellation. Otherwise cancellation MUST propagate after cleanup.

#### Scenario: Account release fails while a submit owns admission
- **GIVEN** an interrupted submit owns admission and may still be waiting for the create gate
- **WHEN** its account release fails or is cancelled
- **THEN** its admission is returned once, the gate is returned only if acquired, and request ownership is cleared
- **AND** last-waiter retirement and idle lease settlement are still attempted when applicable

#### Scenario: Cancellation arrives while cleanup is waiting
- **WHEN** the caller is cancelled during queue detachment, pre-dispatch rollback or account release
- **THEN** cleanup removes the submit's pending entry and counters, completes each applicable release attempt and surfaces cancellation unless a release failed

#### Scenario: An interrupted submit holds a probe
- **WHEN** cleanup runs before the first upstream send attempt
- **THEN** only the matching half-open lease is returned and the next request can claim the probe
- **AND** a replaced lease or an ambiguously attempted send keeps its protection
