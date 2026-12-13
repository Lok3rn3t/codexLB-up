## Why

The release should include current supported versions of its runtime, frontend, build, test and deployment dependencies. Container and CI pins need to agree with the resolved locks.

## What Changes

Audit application and transitive packages, container bases, release tooling, GitHub Actions and deployment inputs. Refresh supported versions and generated metadata together. Preserve protocol-specific forks and established database upgrade boundaries.

## Impact

Release builds retain frozen dependencies, functional checks, upgrade tests and vulnerability checks. Existing deployments keep their storage layout.
