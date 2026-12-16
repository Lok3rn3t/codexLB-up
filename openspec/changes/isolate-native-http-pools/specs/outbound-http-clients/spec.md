## ADDED Requirements

### Requirement: Direct native HTTP pools are isolated by account

Direct Responses streaming and compact exchanges sent through native HTTP egress SHALL partition upstream connection reuse by the selected load-balancer account identity when it is available.

#### Scenario: Two accounts use the same direct HTTP route

- **GIVEN** two different load-balancer accounts use the same direct native HTTP route
- **WHEN** each sends a Responses request
- **THEN** their requests SHALL use separate upstream connection pools
- **AND** requests within one account SHALL remain eligible for connection reuse

#### Scenario: Local account identity stays internal

- **WHEN** two local accounts use the same upstream account identifier
- **THEN** direct native HTTP requests MUST use separate pools
- **AND** the worker MUST NOT forward the local pool key in upstream headers or bodies

### Requirement: Native HTTP client retention is bounded

Each worker SHALL cache at most 256 HTTP clients across all account and transport keys. A cache hit MUST refresh recency.

#### Scenario: A new client displaces an active entry

- **GIVEN** the worker's cache is full
- **WHEN** it successfully constructs a client for another key
- **THEN** it MUST evict the least recently used entry
- **AND** already dispatched requests using that client MUST remain able to complete

#### Scenario: A replacement cannot be built

- **WHEN** a client for a new key fails to initialize
- **THEN** the worker MUST preserve all cached entries and fail that request
