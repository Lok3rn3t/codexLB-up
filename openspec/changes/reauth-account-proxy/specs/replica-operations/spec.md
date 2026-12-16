## ADDED Requirements

### Requirement: OAuth deadlines are independent of the replica time zone

The dashboard SHALL preserve the UTC instant of each browser and device OAuth deadline when storing, looking up and purging flows, regardless of the replica's local time zone.

#### Scenario: A replica outside UTC starts a pending flow

- **GIVEN** a pending OAuth flow with a deadline fifteen minutes in the future
- **WHEN** a replica outside UTC writes the flow to the shared database
- **THEN** a fresh database session SHALL read the same deadline
- **AND** cleanup MUST retain the flow before its deadline
- **AND** cleanup MUST remove the pending flow once its deadline passes
