## ADDED Requirements

### Requirement: Dependency refreshes preserve release reproducibility

A refresh MUST synchronize changed package and toolchain pins with their generated locks and build inputs. The release MUST retain native container checks, the supported database upgrade path and the vulnerability gate.

#### Scenario: Updating application and image dependencies

- **WHEN** the release advances build dependencies
- **THEN** frozen installs use the checked-in resolutions
- **AND** container publication still checks both supported architectures and upgrade compatibility
