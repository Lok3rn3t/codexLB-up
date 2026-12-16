## ADDED Requirements

### Requirement: Operators can confirm API key counter resets

The dashboard SHALL let a writer confirm one or several keys with limits by name and count. It MUST submit only resetUsage=true for those keys, keep credentials, configuration and history intact, refresh counters, and report per-key failures without hiding successes. Read-only users MUST NOT receive reset controls.

#### Scenario: A selected key cannot be reset

- **WHEN** an operator confirms two keys and one request fails
- **THEN** the successful counter reset remains visible and the failed key is identified for retry

#### Scenario: A target changes or access is revoked during a bulk reset

- **WHEN** the latest list cannot verify every selected name, prefix and active limit configuration at confirmation
- **THEN** the dashboard MUST withhold the reset until the operator reviews the refreshed selection and confirms again
- **AND** losing write access or leaving the dialog MUST stop further groups of requests without retrying an in-flight reset
