## ADDED Requirements

### Requirement: Index visible model sources

The migration after credit counter scaling SHALL add a live-row index for request-log model source IDs on SQLite and PostgreSQL. Upgrade MUST be safe to repeat. Downgrade MUST drop only this index. Manual drift detection MUST include the new index.

#### Scenario: History contains soft-deleted rows
- **WHEN** the options endpoint enumerates unfiltered source IDs
- **THEN** it uses bounded source probes and excludes soft-deleted rows without requiring an unbounded distinct scan
