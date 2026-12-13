## ADDED Requirements

### Requirement: Warm bridge admission honors dashboard concurrency caps

Reacquiring an idle stream lease MUST use the current effective account caps, fair-share threshold and routing tunables from one dashboard snapshot for keyed and unkeyed sessions. The proxy MUST resolve that snapshot before taking the pending lock.

#### Scenario: A lower dashboard limit also binds a reused bridge
- **GIVEN** a single allowed slot is occupied and the startup limit is eight
- **WHEN** an idle session needs a stream lease
- **THEN** the bridge rejects admission with the account stream cap error before queueing a turn
- **AND** a held session lease needs no second slot
