## MODIFIED Requirements

### Requirement: Precedence is code default, then environment, then dashboard

For an available T3 setting, a non-NULL dashboard value MUST take precedence over any environment fallback. The code default applies when neither source has a value. This applies equally to fields mapped by `DASHBOARD_HOMES`. Environment overrides, sentinel values, environment gates and min/max merges MUST NOT invert the order. Neither source can activate a feature that is unavailable in this distribution.

Where a capability still mandates an inversion, such as the `rate-limit-reset-credits` toggle gating `auto_redeem_reset_credits_before_expiry`, that specification MUST be amended in the same change that removes the inversion. Until then the inversion remains a tracked defect.

#### Scenario: Dashboard value wins over environment

- **GIVEN** a T3 setting with a non-NULL dashboard value and a different environment value
- **WHEN** the effective value is resolved
- **THEN** the dashboard value is used

#### Scenario: Environment fills a NULL dashboard value

- **GIVEN** a T3 setting whose dashboard value is NULL and whose environment variable is set
- **WHEN** the effective value is resolved
- **THEN** the environment value is used

#### Scenario: Code default applies when neither is set

- **GIVEN** a T3 setting whose dashboard value is NULL and whose environment variable is unset
- **WHEN** the effective value is resolved
- **THEN** the code default is used

#### Scenario: Environment fallback ends when a decision is persisted

- **GIVEN** a dashboard setting with a configured environment fallback
- **WHEN** the operator persists a different value
- **THEN** the persisted value takes precedence over the environment

#### Scenario: Saved preferences do not enable unavailable features

- **GIVEN** a stored telemetry decision or a legacy telemetry environment value
- **WHEN** a fork build runs
- **THEN** the disabled telemetry feature cannot be activated by either preference
