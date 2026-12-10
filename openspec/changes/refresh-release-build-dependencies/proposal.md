# Proposal

## Why

The dependency CI gate rejects withdrawn serde 1.0.229 packages. A complete maintenance refresh also found newer compatible Python, frontend, Rust, container, and chart dependencies.

## What Changes

- Refresh compatible direct and transitive locks, including serde 1.0.230.
- Align container and CI toolchains and update the maintained PostgreSQL chart series.
- Require CI and release image builds to pull their selected base tags before building.
- Preserve documented database, TLS, and patched WebSocket compatibility boundaries.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `release-management`: refresh selected base images during builds and validate updated dependencies before publication.

## Impact

Dependency manifests, lockfiles, Docker build inputs, CI tooling, and Helm dependency metadata. No database migration, endpoint, or required setting is added.
