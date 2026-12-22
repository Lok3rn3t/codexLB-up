## ADDED Requirements

### Requirement: A verified native Lite WebSocket reconnect can leave a quota-rejected anchor behind

The proxy MUST keep a client-anchored delta on its owner. After a confirmed pre-acceptance quota or rate rejection, an independently complete, portable native Lite resend on a new connection MUST be eligible for deterministic selection without proxy reattachment of the rejected response ID. Evidence MUST remain local to matching continuity and expire on replacement completion or anchor retirement.

#### Scenario: The first request followed an empty prewarm

- **GIVEN** a no-generation prewarm completed on the same socket without input, prior context, output or generated tokens
- **AND** the first real request referenced that prewarm and completed with a recorded answer
- **WHEN** its owner rejects a subsequent delta for quota before accepting it
- **THEN** the proxy does not send the delta to another account
- **AND** the empty prewarm does not grant general replay authority or register an owner

#### Scenario: The client retries with its entire history

- **GIVEN** the same key, thread, model and rejected turn on a new native connection
- **WHEN** the unanchored Lite request exactly restates the completed input, terminal output and rejected follow-up and passes portability checks
- **THEN** the proxy preserves the complete conversation and controls without attaching the old response ID
- **AND** the rejected account is excluded from this selection

#### Scenario: A later turn follows multiple client deltas

- **GIVEN** the same socket completed more than one linked Lite request
- **WHEN** the next delta is rejected and a complete client resend arrives
- **THEN** the proof covers the initial input and each subsequent delta and output in order
- **AND** the proxy omits response-owned item identifiers from the verified replacement input
- **AND** the proof stores no message text, images or tool arguments

#### Scenario: Incomplete evidence or hard ownership

- **WHEN** the request is explicitly anchored, the model or turn changes, the history differs, the earlier anchor is unverified, or a hard ownership restriction applies
- **THEN** this extension grants no cross-account handoff

#### Scenario: Other failures and settings

- **WHEN** output has started, the rejection is unrelated to quota or rate, or deterministic failover is disabled or single-account routing applies
- **THEN** the proxy does not use this quota reconnect exception
