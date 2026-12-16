## ADDED Requirements

### Requirement: Direct native HTTP pools are isolated by account

Direct Responses streaming and compact exchanges sent through native HTTP egress SHALL partition upstream connection reuse by the selected load-balancer account identity when it is available.

#### Scenario: Two accounts use the same direct HTTP route

- **GIVEN** two different load-balancer accounts use the same direct native HTTP route
- **WHEN** each sends a Responses request
- **THEN** their requests SHALL use separate upstream connection pools
- **AND** requests within one account SHALL remain eligible for connection reuse
