## ADDED Requirements

### Requirement: Dashboard diagnostics honor quota reserves

An operator-confirmed diagnostic MUST respect personal reserves. Cache isolation plans and runs SHALL exclude accounts at a reserve threshold or without fresh readings for a protected window. Each diagnostic MUST check eligibility again before sending model traffic. A local refusal MUST leave provider health unchanged.

#### Scenario: The selected diagnostic account has a reserve

- **WHEN** the account reaches its configured reserve or lacks usable data for a protected window
- **THEN** the dashboard account test reports a local conflict without sending a model request
- **AND** clearing that reserve restores the existing test path if other policy checks pass

#### Scenario: A cache probe account becomes protected

- **WHEN** a reserve starts blocking an account after the cache test selects it
- **THEN** the affected call reports a local error without sending a model request
- **AND** the next plan excludes the account until it becomes eligible again
