## ADDED Requirements

### Requirement: Image usage counters must be non-negative whole numbers

The Images translator MUST treat negative, fractional, non-finite, boolean and non-numeric token counts as missing. Valid counts, including explicit zero and integral floating-point values, MUST survive translation and settlement. These rules apply to input, output, total and cached token counts.

#### Scenario: Only one valid count is available for a limited batch

- **WHEN** an image succeeds with an invalid input or output count and a valid counterpart
- **THEN** the service MUST settle the valid count once
- **AND** it MUST return HTTP 503 with `usage_settlement_failed` before starting another image

#### Scenario: No valid counts remain

- **WHEN** neither input nor output usage is valid
- **THEN** the service MUST follow its missing-usage release policy
- **AND** a failed provider operation MUST retain its provider error

#### Scenario: Only optional usage details are invalid

- **WHEN** both required counts are valid but the total or cached token count is malformed
- **THEN** the translator MUST derive a missing total from the two valid counts and omit an invalid cached count
- **AND** it MUST preserve valid usage details without changing whether the batch can continue
