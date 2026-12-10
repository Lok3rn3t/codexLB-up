## ADDED Requirements

### Requirement: Release image builds refresh selected base tags

CI and release container builds SHALL pull their selected base-image tags before building. They SHALL retain frozen Python, frontend, and Rust dependency resolution and the existing container, upgrade, and vulnerability gates.

#### Scenario: A maintained base tag receives an update

- **GIVEN** a selected maintained base-image tag has a newer registry manifest
- **WHEN** CI or the release workflow builds the application image
- **THEN** the build resolves the current manifest for that selected tag
- **AND** publication still requires the existing runtime and vulnerability checks
