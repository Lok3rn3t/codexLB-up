## ADDED Requirements

### Requirement: Operators can confirm API key counter resets

The dashboard SHALL let a writer confirm one or several keys with limits by name and count. It MUST submit only resetUsage=true for those keys, keep credentials, configuration and history intact, refresh counters, and report per-key failures without hiding successes. Read-only users MUST NOT receive reset controls.

#### Scenario: A selected key cannot be reset

- **WHEN** an operator confirms two keys and one request fails
- **THEN** the successful counter reset remains visible and the failed key is identified for retry
