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

#### Scenario: Background requests carry the selected account identity

- **WHEN** a quota planner probe or an automation compact ping is dispatched
- **THEN** it MUST supply the selected local account ID for native direct connection reuse
- **AND** the upstream account header MUST retain its normal ChatGPT account semantics

#### Scenario: A planner probe requires an upstream proxy

- **GIVEN** an account has a bound pool or dashboard policy requires a default pool
- **WHEN** the quota planner attempts a warmup
- **THEN** it MUST use the existing account route resolver and record credential-safe route details
- **AND** if the required route is unavailable it MUST send neither a probe nor a follow-up usage refresh
- **AND** it MUST settle any API key reservation with zero usage and record the route failure reason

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
