## ADDED Requirements

### Requirement: Per-account standard quota ceiling

Standard-quota selection, including backoff fallback, MUST exclude an account when its ceiling is zero or effective usage reaches the ceiling in either standard window. An explicit additional-quota route MAY bypass the standard windows.

#### Scenario: An account reaches its configured ceiling

- **GIVEN** an active account with a persisted ceiling of 75%
- **WHEN** routing evaluates the account at 75% usage in a standard window
- **THEN** the account SHALL be excluded from standard quota selection

#### Scenario: The ceiling is zero with no usage sample

- **WHEN** an account with a ceiling of 0 has no recorded standard usage
- **THEN** the account SHALL be excluded from standard quota selection

### Requirement: Account quota ceiling management

The service SHALL expose the persisted `limitPercent` through `GET` and `PUT /api/accounts/{account_id}/quota-limit`. These methods MUST require account-read and account-write permission, respectively. Writes MUST accept a number from 0 to 100 inclusive or `null` to clear the ceiling. Existing accounts SHALL have a null ceiling after migration.

#### Scenario: An operator clears the ceiling

- **GIVEN** a ceiling on an existing account
- **WHEN** an authorized operator updates `limitPercent` to `null`
- **THEN** the change SHALL persist and ordinary eligibility SHALL resume

#### Scenario: An existing account is upgraded

- **WHEN** the quota ceiling migration runs on an existing account
- **THEN** its ceiling SHALL be null and its existing fields SHALL be preserved
