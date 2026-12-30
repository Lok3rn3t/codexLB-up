## Context

The project publishes the same native worker through multiple distribution paths.

## Goals / Non-Goals

Update supported dependencies. Keep the existing API and the supported Python, PostgreSQL and transport contracts.

## Decisions

Use the existing package managers and their frozen installation checks. Treat pinned native transport forks as intentional. Verify both platform manifests before advancing the optional database upgrade helper. Resolve the current Nix input using the existing channel.

## Risks / Trade-offs

Toolchains can introduce stricter lints. Validate the release build and tests and keep the previous tag available for rollback.
