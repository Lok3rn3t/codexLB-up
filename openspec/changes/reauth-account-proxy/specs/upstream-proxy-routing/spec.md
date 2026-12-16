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
