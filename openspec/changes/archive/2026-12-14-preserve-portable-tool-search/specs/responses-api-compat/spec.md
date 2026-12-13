## ADDED Requirements

### Requirement: Portable tool search history survives safe fresh replay

After the existing prefix and owner checks, a fresh replay MUST retain self-contained client tool search calls and outputs in order, strip item identifiers and preserve each call identifier. Search outputs MUST match exactly one call and contain only portable function or custom tool declarations, optionally within one namespace. A search pair alone MUST NOT establish a complete prior response.

#### Scenario: Client discovers a function before a later response
- **WHEN** a full replay contains a completed client search, its matching portable tool list, a completed assistant message and fresh input
- **THEN** both search items and the fresh input survive projection without upstream item IDs

#### Scenario: Search state cannot move
- **WHEN** a search pair is unmatched, duplicated, out of order, server-executed, incomplete, or carries private handles or MCP state
- **THEN** the request is ineligible for account-neutral replay
