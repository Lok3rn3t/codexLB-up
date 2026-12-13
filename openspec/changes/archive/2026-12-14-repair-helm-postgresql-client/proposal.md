## Why

The optional external database initialization Job points to `bitnami/postgresql:16`. The registry no longer serves that tag. The bundled upgrade readiness check already uses the official PostgreSQL client image from the same major series.

## What Changes

- Use the same supported PostgreSQL 16 client image for both helpers and retain private registry overrides.
- Run the noninteractive initialization script with explicit error handling so failed statements stop installation.
- Document the image required by registry mirrors and the maintenance window for the credit schema.

## Impact

Only the opt-in external database initialization Job changes its client and error handling. Existing database servers, storage and upgrade hook phases stay unchanged.
