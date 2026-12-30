## ADDED Requirements

### Requirement: Selective upstream conversation recording

When global recording is off, the existing archive writer MUST record supported upstream conversation traffic only for verified API keys with recording enabled. Each attributable record MUST carry the internal key ID. The global switch, diagnostic suppression, redaction and retention MUST continue to apply. Unattributed traffic MUST follow the global policy.

#### Scenario: Isolate selected keys

- **GIVEN** global recording is off and key A opted in while key B did not
- **WHEN** both keys submit Codex Responses or compact requests
- **THEN** the archive contains only attributable traffic for key A

#### Scenario: Apply a policy change to a later WebSocket turn

- **GIVEN** a WebSocket connection has processed a recorded turn for a key
- **WHEN** the key's policy is disabled and a later turn is accepted with that policy
- **THEN** the later turn produces no archive records while global recording is off

#### Scenario: Preserve global recording

- **GIVEN** global recording is enabled
- **WHEN** a request uses a key with selective recording disabled
- **THEN** the existing recorder records the request as before
