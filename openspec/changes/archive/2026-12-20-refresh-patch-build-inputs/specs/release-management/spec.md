## ADDED Requirements

### Requirement: Consistent dashboard build toolchain

Both Linux image builds, the Compose frontend, CI and the release workflow MUST use the Bun version declared in the frontend package manifest. The checked-in Bun lock and the generated Nix dependency expression MUST describe the same frontend dependencies.

#### Scenario: Refreshing the frontend dependency graph

- **WHEN** the project updates the Bun version or its resolved packages
- **THEN** the CI and release jobs and both container recipes use the declared version
- **AND** a frozen installation followed by `bun run generate:bun-nix` leaves the committed lock and Nix expression unchanged
