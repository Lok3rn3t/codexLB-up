## ADDED Requirements

### Requirement: Operators can inspect account routing and edit reserve and expiry metadata

The account view SHALL distinguish status, observed routing blockers and request-specific constraints. It SHALL show used, remaining and reserved quota and let writers edit or clear a date and reserve percentages. The date MUST NOT change routing, imply renewal or shift with the browser time zone. Expiry sorting MUST place undated accounts last. Overflowing lists MUST allow a visible system scrollbar.

#### Scenario: An account is active but its reserve is reached

- **WHEN** the operator opens account details
- **THEN** the view identifies the limiting window separately from account status and distinguishes hard ownership from soft stickiness

#### Scenario: An operator previews a reserve before enabling it

- **WHEN** a reading is stale or unavailable
- **THEN** the preview warns that protecting that window will block new work even if the usage chart retains a historical percentage
- **AND** changing accounts discards the unsaved draft
