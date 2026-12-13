## ADDED Requirements

### Requirement: Test completion on one active account with explicit consent

POST /api/accounts/{account_id}/diagnostic SHALL require account write permission and explicit confirmation of quota use. It SHALL use one fixed, non-stored HTTP Responses prompt on the selected active subscription account only. It MUST respect the account's configured route, known account catalog restrictions and both service tier prohibitions. It MUST NOT switch to a different account, select an external model source, refresh usage or settle Force Probe health observations.

#### Scenario: Terminal success
- **WHEN** an operator selects an allowed model and tier and the provider completes the test
- **THEN** the result contains the completion outcome, measured times, observed HTTP status and separate requested and reported tiers
- **AND** the generated content is omitted from the result, audit details and conversation archive

#### Scenario: No completion
- **WHEN** a provider accepts the HTTP connection but returns an error, ends early, exceeds a read limit or times out
- **THEN** the test cannot report success, does not expose provider error text and closes the stream

#### Scenario: A request is blocked
- **WHEN** consent is missing, the account is unavailable or the selected speed is prohibited
- **THEN** no inference request is dispatched
