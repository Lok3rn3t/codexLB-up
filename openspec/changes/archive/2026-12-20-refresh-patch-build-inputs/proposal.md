## Why

The proxy, dashboard and native worker have new dependency releases since
1.27.8. The source checkout, CI and images need consistent build inputs.

## What Changes

- Refresh compatible Python, frontend and Rust dependencies and regenerate their locks.
- Verify build tools, Docker base images, CI pins and the bundled PostgreSQL chart.
- Preserve runtime defaults, authentication, supported database versions and existing storage.

## Impact

This change covers dependency maintenance. It introduces no new API, database
migration, configuration key or release channel.
