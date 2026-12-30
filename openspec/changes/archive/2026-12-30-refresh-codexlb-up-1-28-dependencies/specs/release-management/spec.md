## ADDED Requirements

### Requirement: Rust compiler pins stay aligned across distribution paths

The CI compiler installation, dependency audit and both Linux image builds MUST use the Rust version in `rust-toolchain.toml`.

#### Scenario: Refresh the pinned toolchain

- **WHEN** the release updates the Rust compiler
- **THEN** the CI installer and audit select the same version as the workspace
- **AND** the standard and distroless images build the native worker with that version
