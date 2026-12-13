## Why

Frontend patch releases and the PostgreSQL upgrade helper have changed since the last release. A verified refresh keeps the dashboard build reproducible and makes the available update path clear to operators.

## What Changes

- Re-resolve the Python, frontend and Rust dependency graphs within their supported constraints.
- Review container manifests, chart dependencies, CI and Nix pins. Update affected lockfiles and the optional Compose upgrade image.
- Record verified versions and compatibility boundaries for the patch release.

## Impact

Release inputs only. Preserve database volume layout, supported major versions and the native transport contract.
