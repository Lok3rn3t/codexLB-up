## ADDED Requirements

### Requirement: Filter retained request history by upstream

The request list and options endpoints SHALL accept repeated `upstream` parameters for principals with operations write permission. The reserved `subscription_pool` value SHALL select rows whose source ID is null. Every other nonblank value SHALL match the exact stored source ID. The list, count and conversation aggregates MUST apply the same source and existing filters to visible rows before pagination.

#### Scenario: Multiple sources serve the same model
- **WHEN** a caller selects two distinct source IDs and a tier comparison
- **THEN** the list includes matching rows from either source and excludes other sources and soft-deleted requests
- **AND** the total uses the same criteria even when a page contains only one row

#### Scenario: Discover other matching sources
- **WHEN** a caller selects one source
- **THEN** the upstream choices ignore their own selection and retain the other time, account, key, model, tier and status criteria
- **AND** the other facets honor the source filter
- **AND** removed sources retain selectable historical IDs without exposing endpoints, headers or credentials

#### Scenario: Restricted viewer
- **WHEN** a viewer lacks operations write permission
- **THEN** the new source inventory is empty and an explicit upstream filter is forbidden
