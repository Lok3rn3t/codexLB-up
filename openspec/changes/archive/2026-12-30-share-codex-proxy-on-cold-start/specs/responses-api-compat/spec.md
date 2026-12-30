## ADDED Requirements

### Requirement: Concurrent first requests share one application proxy
HTTP and WebSocket dependencies for one application MUST use the same fully initialized proxy service, including during concurrent first access. A failed initialization MUST allow a later retry. Different applications MUST retain separate services. Sharing the service MUST preserve the existing scope and output checks on every transfer.

#### Scenario: Two API keys start conversations at the same time

- **GIVEN** two keys start conversations on a cold application with the same thread and process identifiers
- **WHEN** the owner exhausts its quota before the next visible output and both clients provide complete verified history
- **THEN** each eligible continuation can move to a healthy account with its own previous answer and completed local results exactly once
- **AND** neither key receives another key's history

#### Scenario: Initialization fails before the first request can run

- **WHEN** the first proxy constructor fails
- **THEN** the application exposes no partial service
- **AND** the next successful initialization serves both HTTP and WebSocket callers
