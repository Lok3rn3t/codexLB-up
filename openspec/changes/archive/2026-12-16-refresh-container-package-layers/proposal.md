## Why

A new Debian security package can arrive while a base image digest stays unchanged. BuildKit can reuse a cached package upgrade in that case. The standard and distroless builds use Debian and Alpine packages.

## What Changes

- Refresh compatible application dependencies and the uv builder. Keep the supported runtime lines and frozen resolutions.
- Bypass the cached distribution upgrade stages in CI and release builds. Keep dependency and compiler caches available.
- Cover optional Prometheus imports when running tests with all extras installed.

## Impact

CI and release builds spend additional time resolving system packages. A failed package refresh continues to fail the build. No setting, schema, database major version or API contract changes.
