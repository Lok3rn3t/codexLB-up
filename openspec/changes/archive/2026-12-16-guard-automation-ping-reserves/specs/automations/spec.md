## ADDED Requirements

### Requirement: Automation pings respect personal quota reserves

Manual and scheduled pings MUST check the current account's enabled reserves immediately before compact dispatch. A local refusal MUST NOT send a ping, write an upstream request log, count as a provider attempt or penalize account health.

#### Scenario: The selected account reaches its reserve after scheduling

- **GIVEN** a manual or scheduled slot for an account with an enabled reserve
- **WHEN** the reserve is reached or fresh quota data is unavailable before dispatch
- **THEN** the slot MUST finish with the local reserve error and zero attempts
- **AND** the runner MUST NOT redirect this ping to another account

#### Scenario: A protected account is a fallback candidate

- **GIVEN** a ping failed with a retryable upstream error
- **WHEN** the next candidate is protected by its reserve
- **THEN** the runner MUST skip that candidate and continue within the cycle snapshot
- **AND** if no eligible fallback remains it MUST retain the original failure and attempt count

#### Scenario: The operator clears a reserve

- **WHEN** an operator clears the blocking reserve before dispatch
- **THEN** an otherwise eligible ping MUST be allowed to proceed

#### Scenario: Cancellation during the reserve check

- **WHEN** a running task is cancelled during the reserve check
- **THEN** cancellation MUST propagate without a compact request or a provider failure
