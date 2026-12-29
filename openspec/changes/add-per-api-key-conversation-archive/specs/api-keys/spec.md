## ADDED Requirements

### Requirement: Per-key conversation archive policy

The API key create, patch and response contracts MUST expose `conversationArchiveEnabled`, a boolean defaulting to false for new and existing keys. Omitting it on patch MUST preserve its value. Opting in at creation or explicitly setting the policy on patch MUST require `api_keys:write` and `conversations:read`. Those operations MUST be audited with the actor and internal key ID.

#### Scenario: Enable targeted recording

- **GIVEN** an existing API key with recording disabled
- **WHEN** an authorized writer patches `conversationArchiveEnabled` to true
- **THEN** the API response and subsequent authenticated key policy expose true

#### Scenario: Preserve the recording policy on unrelated edits

- **GIVEN** a key with recording enabled
- **WHEN** an authorized writer patches its name without the archive field
- **THEN** recording remains enabled
