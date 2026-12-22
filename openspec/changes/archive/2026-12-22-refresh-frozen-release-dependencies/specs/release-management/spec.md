## MODIFIED Requirements

### Requirement: Dependency refreshes preserve release reproducibility

A refresh MUST synchronize changed package and toolchain pins with their generated locks and build inputs. The release MUST retain native container checks, the supported database upgrade path and the vulnerability gate.

#### Scenario: Updating application and image dependencies

- **WHEN** the release advances build dependencies
- **THEN** frozen installs use the checked-in resolutions
- **AND** container publication still checks both supported architectures and upgrade compatibility

#### Scenario: Refreshing the native egress worker

- **WHEN** a release updates the native worker dependency graph
- **THEN** a locked build retains the configured native trust roots, proxy support and WebSocket compression
- **AND** building and testing the workspace with the pinned Rust toolchain leaves `Cargo.lock` unchanged
