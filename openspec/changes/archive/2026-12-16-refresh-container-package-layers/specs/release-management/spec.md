## ADDED Requirements

### Requirement: Container builds refresh distribution packages independently of tag changes

CI and release builds MUST run Debian and Alpine package upgrades for the selected Python, Rust and Bun bases, even with unchanged image digests. They MUST retain frozen application dependencies and the existing publication checks.

#### Scenario: Security updates arrive between builds of an unchanged base image

- **GIVEN** cached layers from an earlier build
- **WHEN** CI or release builds the standard image or CI tests the distroless image
- **THEN** each named package upgrade stage executes again
- **AND** the compiler and dependency cache mounts remain available

#### Scenario: Development uses the standalone Bun build

- **WHEN** a developer rebuilds the Compose frontend without cache
- **THEN** Alpine packages are upgraded before installing the frozen frontend dependencies
