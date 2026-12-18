## ADDED Requirements

### Requirement: Personal quota reserves apply to each protected account

Operators SHALL be able to protect a percentage of each account's five-hour and weekly quota independently. Routing MUST exclude an account at or below either configured reserve, including sticky and fallback paths. An enabled reserve MUST block new work when its window lacks usable recent data. A hard owner MUST NOT silently change and already dispatched work MUST finish. The control MUST NOT mutate provider status. Zero SHALL disable a window.

#### Scenario: An account has a weekly reserve of fifteen percent

- **WHEN** the weekly usage reaches 85 percent
- **THEN** new work skips the account until fresh usage is below that threshold or the operator changes the reserve
