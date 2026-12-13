## ADDED Requirements

### Requirement: Request history stores the observed Codex mode

The database MUST store an optional reasoning mode separately from the effective reasoning effort. The migration MUST preserve existing requests, recorded costs and service tiers, and MUST NOT infer a mode for historical rows.

#### Scenario: Upgrade an existing history

- **WHEN** an operator upgrades a database containing fixed xhigh or max requests
- **THEN** those requests retain their effort and have a null mode
- **AND** new rows can independently record Ultra or Persistent

#### Scenario: Restore a prior application schema

- **WHEN** the migration is reversed and reapplied
- **THEN** the original request fields remain readable
- **AND** an existing mode column is safe to encounter during upgrade
