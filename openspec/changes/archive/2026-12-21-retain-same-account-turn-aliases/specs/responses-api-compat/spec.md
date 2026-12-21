## ADDED Requirements

### Requirement: A same-account HTTP bridge reset retains local turn routing

When a fenced durable continuity clear succeeds on the same non-null, non-retired account, the repository MUST retain only registered `turn_state` aliases matching the proxy's generated token format in the same key scope. It MUST clear the stored response, upstream turn state, input fingerprint, input count, pending calls and all other aliases. A retained routing token MUST NOT authorize cross-account replay or restore a discarded response.

#### Scenario: The client returns after a rejected anchor is retired

- **GIVEN** an owned bridge with registered local turn tokens and a rejected response
- **WHEN** the owner clears continuity while keeping the same account
- **THEN** both HTTP and WebSocket generated turn aliases still resolve to that account in their original API key scope
- **AND** the rejected response, session header, malformed tokens and opaque upstream aliases no longer resolve through the alias table

#### Scenario: Rebinding to a new account cannot transfer old tokens

- **WHEN** a continuity clear changes the account, starts from a null account or finds a timestamp or scope marking retired continuity
- **THEN** all prior aliases are deleted

#### Scenario: A stale clear loses its fence

- **WHEN** the API key scope, lease epoch, owner or either expected anchor does not match the clear request
- **THEN** the clear reports failure and leaves the new anchors and aliases intact
