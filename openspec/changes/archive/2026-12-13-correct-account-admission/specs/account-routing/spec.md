## ADDED Requirements

### Requirement: Runtime pressure stays distinct from measured exhaustion

The selector MUST treat the configured lease weight as percentage points per standard token reservation. When measured usage is below 100%, runtime pressure alone MUST NOT signal exhaustion or reduce an existing measurement. Reset drain MUST compare full hours until the next applicable reset before comparing remaining capacity.

#### Scenario: A healthy Plus account retains weight under load
- **GIVEN** a Plus account with a measured weekly usage of 20% and no additional in-flight penalty
- **WHEN** it reserves 10,240 tokens with the default lease weight
- **THEN** its effective weekly usage is 21% and persisted usage remains 20%

#### Scenario: Earlier reset in the same day
- **WHEN** reset drain compares eligible accounts resetting in one and twenty hours
- **THEN** it prefers the account resetting in one hour
