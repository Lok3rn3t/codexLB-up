## ADDED Requirements

### Requirement: Dashboard API-key usage reset

An operator with API-key write access SHALL be able to confirm a usage reset for a single key with limits or for a selection of such keys. Reset SHALL preserve credentials, key identity, configured limits, and historical request logs.

#### Scenario: Confirm a single key reset

- **GIVEN** an operator can edit a key with configured limits
- **WHEN** the operator confirms the usage reset for that key
- **THEN** the dashboard SHALL refresh the displayed limit usage after the reset
- **AND** the existing credential SHALL remain valid

#### Scenario: Retry a partially failed selection

- **GIVEN** an operator selects multiple keys with configured limits
- **WHEN** the operator confirms the reset and only some keys reset successfully
- **THEN** the dashboard SHALL identify each failed key
- **AND** only the failed keys SHALL remain selected for retry

#### Scenario: Eligibility changes during confirmation

- **GIVEN** the reset dialog was opened for specific key IDs
- **WHEN** the inventory changes
- **THEN** the dialog MUST show only those original IDs that still have limits, using current names and prefixes
- **AND** the dialog MUST disable confirmation when none remain or write access is lost
- **AND** newly eligible keys MUST NOT be added to the selection

#### Scenario: The server inventory changes before submission

- **WHEN** the operator confirms a reset
- **THEN** the dashboard MUST refresh the key list before sending any reset
- **AND** if the refresh fails or changes the displayed targets, the dashboard MUST wait for a new confirmation
- **AND** closing the dialog or losing access MUST prevent any further reset requests from that confirmation
- **AND** if a queued key disappears or loses its limits in the current inventory, the dashboard MUST skip it
