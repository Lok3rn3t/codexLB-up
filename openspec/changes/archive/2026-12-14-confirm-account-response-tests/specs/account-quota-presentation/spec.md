## ADDED Requirements

### Requirement: Confirm a quota-consuming account test

The account dashboard SHALL offer a separate response test only to operators who can write to active accounts. It SHALL disclose real quota consumption and require an explicit run action. It MUST NOT run on opening, changing the selection or retrying in the background. Offered models MUST exclude source-only entries and models that do not support the API.

#### Scenario: Confirm a Fast test
- **WHEN** the operator chooses Fast and runs the test
- **THEN** the dashboard sends one confirmed diagnostic request for the selected account and model with the priority tier
- **AND** it shows the outcome, observed HTTP status, measured times and separate requested and reported speeds
- **AND** a missing reported tier remains unconfirmed

#### Scenario: Change the selection
- **WHEN** the operator changes model, speed or account or closes the dialog
- **THEN** the previous result is no longer displayed
- **AND** no additional request is submitted without a new confirmation
