## ADDED Requirements

### Requirement: Public failure events identify the model

When a model is known, public Responses SSE failures and their synthetic creation snapshots MUST retain it. A model reported in a response envelope takes precedence over the effective request model. Error details, native stream framing, replay eligibility and usage settlement MUST follow the existing contract.

#### Scenario: The provider never sends a creation event

- **WHEN** an account-backed or source-routed request fails before creation with a known request model
- **THEN** the public creation and failure events include the request model and preserve the failure
- **AND** no completion event or extra upstream request is generated

#### Scenario: The provider reports a different model

- **WHEN** a response envelope names the actual model before a truncated stream or normalized error
- **THEN** the public failure carries the reported model
- **AND** native Codex and unparseable source data retain their existing behavior

### Requirement: Incompatible bridge admission returns a local refusal

A bridge rejection that preserves an incompatible pending handoff before enqueue or dispatch MUST reach native callers as a local 503 with `upstream_unavailable`. It MUST NOT grant additional replay eligibility.

#### Scenario: Pending admission has a different owner
- **WHEN** the bridge refuses the new turn before sending it
- **THEN** the native HTTP response carries the rejection instead of an empty successful body

### Requirement: Local capacity refusal creates no new dispatch owner

A raw stream rejected by the local account response-create lease gate before dispatch MUST NOT establish a new payload owner. Existing file, session, previous-response, turn-state and payload ownership constraints MUST remain in force. An upstream error code alone MUST NOT establish a local refusal.

#### Scenario: A saturated account never receives the request
- **WHEN** the first choice refuses a local lease for a fresh request with history and another account is eligible
- **THEN** the retry excludes the first choice and can send the unchanged request to the alternate
- **AND** the first choice never receives that payload

#### Scenario: A file already has an owner
- **WHEN** the owner cannot grant a response-create lease
- **THEN** the request stays with that owner under the existing capacity wait policy

### Requirement: Direct WebSocket replay precedes the queued turn

When a reader ends with a replay authorized by the existing pre-creation policy, the proxy MUST dispatch that replay before admitting a newer prepared turn. It MUST retain at most one deferred turn, reuse its reservation and heartbeat, and settle any abandoned ownership on shutdown.

#### Scenario: The upstream closes during preparation or admission

- **GIVEN** the first turn holds the gate and has received no creation event
- **WHEN** a clean close allows replay while the second turn is being prepared or waiting on the gate
- **THEN** the replacement connection receives the first turn followed by the second, once each
- **AND** the first creation event allows admission to resume before completion

#### Scenario: A deferred turn is cancelled

- **WHEN** the WebSocket scope ends during replay or resumed admission
- **THEN** the pending admission task is cancelled and joined
- **AND** the unsent turn releases its reservation, heartbeat and gate ownership without dispatch
