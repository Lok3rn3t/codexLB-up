## ADDED Requirements

### Requirement: Synthetic traffic respects personal reserves

Synthetic traffic SHALL honor enabled per-account reserves, including scheduled starts. Operators MUST be able to resume routing by clearing a reserve without rotating credentials.

#### Scenario: A protected account would otherwise warm up

- **WHEN** the account is at the configured quota floor
- **THEN** the proxy does not spend that account's reserved capacity on a new warm-up
