## ADDED Requirements

### Requirement: Standalone search works under both public prefixes

The proxy SHALL expose POST alpha/search on /v1 and /backend-api/codex with and without a final slash. Each path MUST use the existing authenticated control handler, single media type, unchanged body and query, and the same response filtering and error handling.

#### Scenario: Search from a versioned base URL

- **WHEN** a client posts a search to /v1/alpha/search/
- **THEN** the request reaches the same account selection and upstream path as /backend-api/codex/alpha/search without a redirect
