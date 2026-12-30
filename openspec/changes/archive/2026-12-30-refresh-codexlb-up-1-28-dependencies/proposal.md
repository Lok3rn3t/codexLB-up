## Why

The 1.28.0 release needs reproducible backend, frontend and native builds with the latest compatible dependencies. Different compiler versions in CI and container builds can hide a broken native release.

## What Changes

- Resolve compatible Python, Bun and Cargo dependencies. Keep lockfiles and Nix inputs consistent.
- Update the Rust and OpenSpec versions together with their consumers and verify the selected multi-platform images.
- Keep the existing database major, release gates and native transport features.

## Capabilities

### Modified Capabilities

- `release-management` covers reproducible dependency and toolchain updates.

## Impact

Build inputs, installation locks, CI and maintenance tests. No new operator settings or data migrations.
