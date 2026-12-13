## MODIFIED Requirements

### Requirement: API keys can restrict client-selected reasoning efforts

The dashboard API MUST accept and return optional `allowedReasoningEfforts`. Null or absent means unrestricted. Non-null lists MUST contain only `minimal`, `low`, `medium`, `high`, `xhigh`, `max`, `ultra` or `persistent`. Normalize whitespace, case, duplicates and order. Writes MUST reject empty lists. Storage and writes MUST prevent conflicts with `enforcedReasoningEffort`, including concurrent writes. Malformed stored policies MUST fail closed and survive unrelated edits.

#### Scenario: Create an effort-selectable key

- **WHEN** an administrator creates an API key with
  `allowedReasoningEfforts: ["XHIGH", "low", "high", "low"]`
- **THEN** the response returns `allowedReasoningEfforts` as
  `["low", "high", "xhigh"]`
- **AND** `enforcedReasoningEffort` is null

#### Scenario: Reject an empty allowlist

- **WHEN** an administrator creates or updates an API key with
  `allowedReasoningEfforts: []`
- **THEN** the dashboard API returns 400
- **AND** the API key is not changed

#### Scenario: Reject conflicting reasoning policies on update

- **GIVEN** an API key has `enforcedReasoningEffort: "low"`
- **WHEN** an administrator updates only `allowedReasoningEfforts` to
  `["low", "medium"]`
- **THEN** the dashboard API returns 400
- **AND** the existing fixed effort remains unchanged

#### Scenario: Existing key remains unrestricted

- **GIVEN** an API key created before `allowedReasoningEfforts` existed
- **WHEN** it is read or used without that field configured
- **THEN** its response contains `allowedReasoningEfforts: null`
- **AND** no reasoning-effort allowlist is applied

#### Scenario: Unrelated edit preserves a malformed fail-closed policy

- **GIVEN** an API key exposes an empty allowlist sentinel for malformed stored
  policy data
- **WHEN** an administrator changes only its name
- **THEN** the dashboard update omits `allowedReasoningEfforts`
- **AND** the malformed persisted policy is not replaced with null

#### Scenario: Concurrent policy conflict returns a validation error

- **GIVEN** concurrent updates try to set a fixed effort and an allowlist on
  the same unrestricted key
- **WHEN** the database mutual-exclusion constraint rejects the losing update
- **THEN** the dashboard API returns its normal invalid API-key payload error

#### Scenario: Configure a Persistent key

- **WHEN** the operator saves Persistent as a fixed effort or an allowed effort
- **THEN** the key API returns the same canonical mode
- **AND** existing mutual exclusion and validation rules apply
