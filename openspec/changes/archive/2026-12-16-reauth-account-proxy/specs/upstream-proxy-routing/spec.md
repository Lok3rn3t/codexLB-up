## ADDED Requirements

### Requirement: Account-scoped OAuth reauthentication

For targeted account reauthentication, OAuth device-code and token-exchange requests SHALL use the intended account's outbound routing policy. New OAuth enrollment SHALL use the bootstrap routing policy.

#### Scenario: An account has its own outbound binding

- **GIVEN** a targeted reauthentication flow for an account bound to an outbound proxy
- **WHEN** codex-lb requests a device code or exchanges a token
- **THEN** the request SHALL follow the intended account's binding and failure policy

#### Scenario: OAuth enrollment has no target account

- **GIVEN** a new OAuth enrollment
- **WHEN** codex-lb contacts the OAuth provider
- **THEN** the existing bootstrap routing policy SHALL apply

#### Scenario: Unknown target at start

- **WHEN** an operator starts browser or device reauthentication with an unknown account ID
- **THEN** the service MUST reject the request with HTTP 404 before creating a flow or contacting the provider

#### Scenario: An account disappears during reauthentication

- **GIVEN** a pending browser or device flow whose target row has been purged
- **WHEN** the service is about to contact the OAuth provider
- **THEN** the flow MUST fail before sending another provider request
- **AND** the service MUST NOT create a replacement account

#### Scenario: A pending deletion can still be superseded

- **GIVEN** the intended account is marked for deletion but its row still exists
- **WHEN** a targeted reauthentication is attempted
- **THEN** the existing account route and identity checks SHALL still apply
