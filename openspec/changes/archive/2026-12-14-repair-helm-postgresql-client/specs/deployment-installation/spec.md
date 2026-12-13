## ADDED Requirements

### Requirement: Helm PostgreSQL helper Jobs use a supported client image

The optional external database initialization Job and bundled database readiness check MUST use the official PostgreSQL 16 Alpine client image under the configured global registry or Docker Hub. The initialization Job MUST stop on SQL errors. The chart MUST retain the existing hook phases and MUST NOT enable external initialization for a bundled installation.

#### Scenario: An operator mirrors the helper image

- **GIVEN** a registry override of `mirror.example`
- **WHEN** an external install with database initialization is rendered
- **THEN** the corresponding helper uses `mirror.example/library/postgres:16-alpine`

#### Scenario: An external database rejects initialization

- **GIVEN** the external initialization hook is enabled
- **WHEN** PostgreSQL rejects a setup statement
- **THEN** the client exits with a failure before running later setup statements

#### Scenario: Bundled deployments keep their own database

- **GIVEN** bundled PostgreSQL is enabled
- **WHEN** the chart is rendered even with `dbInit.enabled=true`
- **THEN** no external initialization Job is emitted
- **AND** the upgrade readiness check uses the same client image under the registry accepted by the subchart
