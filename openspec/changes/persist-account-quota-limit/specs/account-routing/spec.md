## ADDED Requirements

### Requirement: Per-account standard quota ceiling

The account management API SHALL expose the persisted nullable `limitPercent` via `GET /api/accounts/{account_id}/quota-limit` and `PUT /api/accounts/{account_id}/quota-limit`. Reads MUST require account-read permission. Writes MUST require account-write permission. A `null` value MUST clear the ceiling. Valid numeric values range from 0 to 100 inclusive. For standard quota traffic, an account SHALL be ineligible if the ceiling is 0 or the current effective usage in either standard window is greater than or equal to the ceiling. The ceiling SHALL also apply to backoff fallback. Explicit additional-quota routing MAY continue to bypass the standard windows as before.

#### Scenario: An account reaches its configured ceiling

- **GIVEN** an active account with a persisted ceiling of 75%
- **WHEN** routing evaluates the account at 75% usage in a standard window
- **THEN** the account SHALL be excluded from standard quota selection

#### Scenario: An operator clears the ceiling

- **GIVEN** a ceiling on an existing account
- **WHEN** an authorized operator updates `limitPercent` to `null`
- **THEN** the change SHALL persist and ordinary eligibility SHALL resume

#### Scenario: The ceiling is zero with no usage sample

- **WHEN** an account with a ceiling of 0 has no recorded standard usage
- **THEN** the account SHALL be excluded from standard quota selection
