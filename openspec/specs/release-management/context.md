# Fork release

The user requested a GitHub prerelease and a separately named PyPI package for
Lok3rn3t/codexLB-up. The upstream `codex-lb` namespace must remain independent.
The first fork candidate is `v1.25.0-beta.10` (`1.25.0b10` on PyPI).

The Trusted Publisher configuration is GitHub owner `Lok3rn3t`, repository
`codexLB-up`, workflow `release.yml`, environment `pypi`. Package-name
normalization follows Python packaging rules; import packages and console
commands retain their established names. Installing both distributions into
one Python environment would overlap their `app` module and commands, so use
an isolated environment or `uvx --from codexLB-up==1.25.0b10 codex-lb`.

The two frontend failures found during release validation are unchanged
upstream assertions with US-formatted numeric literals. Expected strings must
use the same locale-sensitive formatting contract as the existing UI.

The fork's default branch is `codexLB-up`. This initial fork release uses an
explicit version tag and OIDC publishing, without the upstream
`RELEASE_PLEASE_TOKEN` setup. Inherited release-please automation and container
publishing jobs are restricted to the upstream repository. The CI push trigger
tracks the fork branch, while the inherited `main` branch remains available.
The fork-specific distribution guide is the package's PyPI long description.

Validation uses local release-tooling regressions, the installed wheel and its
packaged migrations/static assets, frontend build/lint, and workflow lint.
Provider traffic and Nix builds are outside this release verification.

Observed verification: 68 release-tooling tests passed; 26 telemetry tests
passed; both locale-sensitive UI suites passed (12 tests); frontend build and
lint passed. Fork wheel/sdist passed Twine, included 84 JS and one CSS asset,
and the installed-wheel smoke passed migrations, CLI, health, and static routes.
Actionlint passed for all changed workflows. The complete frontend suite is
also rerun after the assertion fixes, with its result recorded in release notes.

## Stable release and original beta.9 upgrade

The stable 1.25.0 flow extends the first prerelease to Docker amd64/arm64 and
Helm publishing for this fork. Image promotion requires startup smoke checks,
the Trivy severity gate, and an upgrade check from the immutable upstream beta.9
image. PyPI and GitHub publication follow the required image/chart checks.

The user explicitly requested an additional README migration block. A short
Quick Start subsection links to the full backup, cutover and rollback procedure
in `docs/distribution.md`. The original data mount and encryption key must stay
together; the database engine and PostgreSQL version do not change.

The original `codex-lb==1.25.0b9` schema predates three inherited revisions.
All 261 original revision files remain unchanged. A local isolated upgrade
using the verified published source preserved common-column contents across
67 retained tables, including encrypted credentials, password/TOTP, API keys,
settings and history. The container gate separately exercises both real images
and a subsequent restart on one disposable volume without external networking.
The removed subscription-overflow storage is an intentional upstream retirement;
the old app cannot safely restart against the upgraded schema. Rollback must
use the old image and pre-upgrade backup. Disabling schema migrations causes
the expected older-schema startup refusal; stamping or replacing the database
is not an upgrade workaround.

The real Docker upgrade and restart check passed on `c8ac36d7` in
CI job `133185472572`. Its evidence was preserved locally before the maintainer
requested removal of the old Actions runs; subsequent CI reruns the same gate.
This confirms the original beta.9 image-to-fork transition on disposable Linux
amd64 SQLite data; no production database was accessed or modified.

## Platform-specific release checks

One Docker runner can reject a second architecture pulled under the same index
digest with `cannot overwrite digest`. Release checks resolve the built index
using `docker buildx imagetools inspect --raw`, then load each executable child
by its own digest. For example, amd64 and arm64 smoke checks use distinct
`repository@sha256:...` references even though both belong to one release index.
The amd64 child also feeds the upgrade and vulnerability checks. Missing or
ambiguous platforms fail resolution; attestation descriptors are excluded from
execution but retained when the complete parent index is promoted.

Docker documents the index and attestation descriptor shapes in its
[imagetools inspect reference](https://docs.docker.com/reference/cli/docker/buildx/imagetools/inspect/).

The first distinct-child run passed amd64 startup, but ARM64 under QEMU reached
the schema head and did not become ready within the retry budget. Release runtime
checks therefore use separate native x64 and ARM64 runners. Both smoke jobs must
succeed before the amd64 upgrade/security/promotion job runs; final publication
still depends on that promotion job. The same readiness budget and native-worker
assertions remain in place. QEMU is used only to build the multiarchitecture image.
GitHub lists `ubuntu-24.04-arm` as a
[standard ARM64 runner](https://docs.github.com/en/actions/reference/runners/github-hosted-runners).

Stable `v1.25.0` was published from `5007c731` in successful release run
`43854085727`. Both native platform checks, original beta.9 upgrade/restart,
Trivy, PyPI, and GitHub publication passed. Downloaded GitHub, PyPI, and build
artifact checksums match; GHCR aliases point to the verified multiarchitecture
index. Detailed evidence is recorded in
`openspec/changes/archive/2026-11-16-publish-full-fork-release/verification.md`.

## Explicit container prerelease rebuild

Manual Release dispatch can set `skip_pypi=true` for a prerelease when its
Python filenames were previously published and cannot be reused. This publishes
GitHub assets, Docker and Helm after the normal gates, without advertising a
new PyPI package. Stable releases reject the option. Replacing an existing tag
is a separate owner decision; retain the old commit and image digest in the
release notes and avoid concurrent tag-triggered and manual publication runs.

## Publication after a merged beta PR

After checking the exact candidate SHA and merge tree, the beta publisher
tags the merge with the repository workflow token and dispatches `release.yml`
at that tag. For example, the fork dispatches `v1.26.0-beta.3` with
`skip_pypi=true`. Docker and Helm verification precede the public GitHub
prerelease. The upstream dispatch continues to require PyPI. If dispatch fails
after the tag push, retrying the publisher verifies the existing tag's target.

## Dependency refresh for 1.27.2

CI and release builds pull selected maintained base tags while retaining frozen application locks and the existing release gates. See the [dependency refresh context](../../changes/archive/2026-12-10-refresh-release-build-dependencies/context.md).

## Stable 1.27.2 publication

See the [release decision and verification evidence](releases/1.27.2.md).

## Stable 1.27.3 publication

See the [release decision, migration review and upstream selection](releases/1.27.3.md).

## Stable 1.27.4 publication

See the [release decision, compatibility checks and migration review](releases/1.27.4.md).

## Stable 1.27.5 publication

See the [release decision and migration timings](releases/1.27.5.md) and the [dependency review](releases/1.27.5-dependencies.md).

## Refreshing distribution packages

An unchanged base image can have newer packages in the distribution repositories. The CI and release builds refresh the Rust, Bun and Python base stages on each build. See the [cache behavior](../../changes/archive/2026-12-16-refresh-container-package-layers/context.md) and [dependency review](../../changes/archive/2026-12-16-refresh-container-package-layers/dependency-review.md) for the local Buildx command and verification limits.

## Stable 1.27.6 publication

See the [release decision, account migration rehearsal, contributor credits and build checks](releases/1.27.6.md).

## Stable 1.27.7 publication

See the [release decision, updater setup and upgrade rehearsal](releases/1.27.7.md).
The Helm example in the release notes selects the existing external database
mode and links to the bundled installation guide. A bare chart install uses
a placeholder password and lacks a first-install migration path.

## Stable 1.27.8 publication

See the [release decision and manual upgrade checks](releases/1.27.8.md).
The optional deployment operator is retired. The footer continues to link
to the latest stable release. Separately installed services require
[explicit retirement](../deployment-updates/context.md).

## Stable 1.27.9 publication

See the [release decision and verification limits](releases/1.27.9.md).
The bridge cleanup fix, dependency refresh and OpenCode examples ship together.
The owner approved skipping the production beta after green CI. The manual
upgrade from 1.27.8 has no new database migration.

## Version 1.27.10 preparation

See the [scope, verification limits and upgrade steps](releases/1.27.10.md).
Large Codex turns can use HTTP before uploading a WebSocket frame. The
bridge keeps local routing after a same-account response reset. No new
database migration is required from 1.27.9.

## Stable 1.27.11 publication

See the [release decision, verification and upgrade steps](releases/1.27.11.md).
The release covers Codex stream interruptions, recovery after a quota
rejection and model discovery for subscription transcription. It keeps
the dependency versions and database schema of 1.27.10.

## Windows socket cleanup

During a loopback cancellation test the Windows event loop could wait
indefinitely for a closed connection. Workers built with Tokio 1.54.2 and
1.55.0 reproduced the issue on CPython 3.13.17 and 3.13.18. A reset during socket shutdown
interrupted the event loop callback before it detached the transport from
its server. The wait occurred during local server shutdown.

The [CPython 3.14.11 proactor](https://github.com/python/cpython/blob/v3.14.11/Lib/asyncio/proactor_events.py)
handles this connection error before detaching the transport. Repeating the
same scenario 100 times per worker on that interpreter passed. See
[Windows troubleshooting](../../../docs/troubleshooting.md#streaming).
Python 3.13 remains the project minimum. The Linux images use 3.14.11.

The manual [Windows startup workflow](../../../.github/workflows/windows-startup.yml)
checks both Python series with frozen dependencies. It exercises SQLite
paths, memory monitoring, worker communication and application startup.
The cancellation experiment uses a separate loopback server and native worker.

The [December dependency review](../../changes/archive/2026-12-22-refresh-frozen-release-dependencies/dependency-review.md)
lists the worker versions, compatible package updates and image checks.

## Stable 1.27.12 publication

See the [release decision, verification and upgrade steps](releases/1.27.12.md).
The catalog checks active accounts in the caller's scope and retains
explicitly assigned audio sources. This version includes the December
dependency refresh and keeps the database schema from 1.27.11.

## Stable 1.27.13 publication

See the [scope, upgrade precautions and verification](releases/1.27.13.md).
This version adds two dashboard columns and a separate 14-day file policy.
Back up diagnostic archives before starting a new replica. Recording remains
optional and defaults to off.

## Reproducing the 1.28.0 builds

The [dependency review](../../changes/archive/2026-12-30-refresh-codexlb-up-1-28-dependencies/dependency-review.md)
records the versions, checks and retained constraints. For example, changing
the Rust pin in just one Dockerfile can produce a different native worker
from the one CI tested. The packaging and workflow tests read the expected
compiler version directly from the workspace toolchain.

## Stable 1.28.0 publication

See the [release decision, migration rehearsal and rollback notes](releases/1.28.0.md).
This release preserves verified history during a quota handoff. Both new
API key policies require an explicit opt-in. An existing global recording
choice still covers all supported traffic.
