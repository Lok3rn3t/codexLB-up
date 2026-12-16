## ADDED Requirements

### Requirement: Selectable API-key observation windows

API-key detail SHALL default to seven days and offer 7, 30, 60 and 90 day observation windows. Totals and trends SHALL reflect the same selected window. The existing seven-day usage endpoint SHALL remain available.

#### Scenario: An operator chooses a longer window

- **GIVEN** an operator can view an API key and it had requests 20 days ago
- **WHEN** the operator changes the detail window from 7 to 30 days
- **THEN** the detail totals and trend SHALL include those older requests
- **AND** changing back to 7 days SHALL restore the seven-day view
