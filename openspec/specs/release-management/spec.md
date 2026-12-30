# release-management Specification

## Purpose
Governs the release channels of codex-lb: the stable path owned by release-please and the PR-driven beta channel layered on it. Beta releases must be prepared through release PRs, publish as GitHub prereleases on merge, never advance stable aliases or the stable manifest, and withdraw public release metadata when publishing fails, so stable promotion stays release-please owned and every release-managed version field is guarded.

## Requirements

### Requirement: Beta releases are prepared through release PRs

Beta releases SHALL be prepared by an automatically maintained pull request against `main` that updates the release-managed version files to `X.Y.Z-beta.N`. The beta preparation flow SHALL run after release-please completes and after pushes to `main`, SHALL derive `X.Y.Z` from the open release-please PR branch, and SHALL do nothing when there is no open release-please PR. Beta release PRs SHALL NOT update `.github/release-please-manifest.json` because stable version ownership remains with release-please.

#### Scenario: automation syncs the next beta from the release-please PR

- **GIVEN** release-please has opened or updated `release-please--branches--main` with `pyproject.toml` version `1.19.0`
- **WHEN** the beta PR sync workflow runs
- **THEN** it creates or updates a pull request that sets release-managed files to `1.19.0-beta.N`
- **AND** `N` is one higher than the highest existing `v1.19.0-beta.N` tag
- **AND** `.github/release-please-manifest.json` remains unchanged

#### Scenario: automation is idle without a release-please PR

- **GIVEN** there is no open release-please PR targeting `main`
- **WHEN** the beta PR sync workflow runs
- **THEN** it exits without creating a beta release pull request

#### Scenario: automation ignores forked release-please branch names

- **GIVEN** a fork has an open pull request whose head branch is named `release-please--branches--main`
- **WHEN** the beta PR sync workflow looks for the release-please PR
- **THEN** it ignores that pull request unless the head repository owner is the canonical repository owner
- **AND** it requests enough open pull requests to avoid missing the canonical release-please PR during high-PR-volume periods

#### Scenario: merged beta release already covers main

- **GIVEN** tag `v1.19.0-beta.1` points to `HEAD`
- **AND** release-managed files all contain `1.19.0-beta.1`
- **WHEN** the beta PR sync workflow runs for base version `1.19.0`
- **THEN** it exits without creating `1.19.0-beta.2`

#### Scenario: automation-generated beta PR starts unvalidated

- **GIVEN** the beta PR sync workflow creates or updates `release/beta-1.20.0-beta.3`
- **WHEN** it writes the pull request body
- **THEN** the body includes a `Release-candidate validation` section
- **AND** the section records the exact beta PR head SHA as the validated candidate placeholder
- **AND** backend, frontend, wheel/package, Docker/container, and live upstream/account smoke checklist items start unchecked

### Requirement: Merged beta release PRs publish GitHub prereleases

When a pull request from the same repository's `release/beta-*` branch is merged into the repository's default branch, the release automation SHALL verify that all release-managed version files agree on a beta version, require release-candidate validation evidence for the exact merged pull request head SHA, verify that the published merge commit tree matches that validated head tree, create the matching `vX.Y.Z-beta.N` tag at the merge commit, and dispatch the Release workflow once at that tag with the same tag input. The fork SHALL pass `skip_pypi=true` and the upstream repository SHALL retain PyPI publication. The publisher SHALL use the repository's `GITHUB_TOKEN` for tag creation and workflow dispatch. The dispatched workflow SHALL create the GitHub prerelease only after the required artifact checks succeed. Re-running the workflow after the tag already exists SHALL be safe and SHALL NOT create a second tag. Before merge, the beta release guard SHALL require release-candidate validation evidence for canonical `release/beta-X.Y.Z-beta.N` pull requests whose checked-out tree already contains the matching beta version, even when the release-managed version files are unchanged relative to the base branch.

#### Scenario: beta PR merge publishes a prerelease tag

- **GIVEN** a merged pull request in the fork from `release/beta-1.19.0-beta.1`
- **AND** release-managed files all contain `1.19.0-beta.1`
- **AND** the pull request body contains checked release-candidate validation evidence for the exact merged pull request head SHA
- **AND** the merge commit tree matches the validated pull request head tree
- **WHEN** the beta publish workflow runs
- **THEN** it creates tag `v1.19.0-beta.1` at the merge commit
- **AND** it dispatches Release for that tag with PyPI skipped
- **AND** the successful artifact workflow publishes the GitHub prerelease, Docker image, and Helm chart

#### Scenario: inconsistent release metadata is blocked

- **GIVEN** a pull request changes one or more release-managed version files
- **AND** the release-managed files do not all contain the same version
- **WHEN** the CI beta release guard runs
- **THEN** it fails before deciding whether the change is stable or beta
- **AND** it reports the mismatched release-managed file versions

#### Scenario: canonical beta PR with unchanged metadata still requires validation

- **GIVEN** `main` already contains release-managed files set to `1.20.0-beta.3`
- **AND** a pull request from `release/beta-1.20.0-beta.3` targets `main`
- **WHEN** the beta release guard evaluates the pull request before merge
- **THEN** it requires release-candidate validation evidence for the pull request head SHA
- **AND** it fails while that evidence is missing, even though the release-managed version files are unchanged relative to `main`

#### Scenario: Retry after the tag exists

- **GIVEN** the validated beta merge already has its expected tag
- **WHEN** a maintainer retries the publish workflow
- **THEN** the workflow verifies the tag resolves to the exact merge commit before requesting publication
- **AND** a tag pointing at a different commit causes the workflow to fail before dispatch

#### Scenario: Upstream beta publication retains PyPI

- **WHEN** the upstream repository dispatches Release for a validated merged beta
- **THEN** the dispatch targets the matching tag and passes `skip_pypi=false`

### Requirement: Prerelease artifacts do not advance stable aliases

The release publishing workflow SHALL accept both stable tags (`vX.Y.Z`) and prerelease tags (`vX.Y.Z-alpha.N`, `vX.Y.Z-beta.N`, `vX.Y.Z-rc.N`). For prerelease tags, Docker publishing SHALL NOT update `latest`, `X`, or `X.Y` aliases, and the GitHub Release SHALL remain marked as a prerelease and not latest. Stable tags SHALL retain existing stable aliases and latest-release behavior.

#### Scenario: beta release publishes beta-only Docker tags

- **GIVEN** release tag `v1.19.0-beta.1`
- **WHEN** the release publishing workflow builds the Docker image
- **THEN** it publishes the exact version tag `1.19.0-beta.1`
- **AND** it MAY publish channel tag `beta`
- **AND** it MUST NOT publish or update `latest`, `1`, or `1.19`

### Requirement: Stable release promotion remains release-please owned

A beta-tested release train SHALL be promoted by merging the normal
release-please stable release PR for the corresponding base version. Stable
promotion SHALL rebuild PyPI, Docker, Helm, and GitHub Release artifacts with
the stable version instead of retagging prerelease artifacts.

Before the stable release PR for `X.Y.Z` is merged, every change in the
release candidate SHALL either be covered by a `vX.Y.Z-beta.N` prerelease
that has been published and deployed to at least one production-scale
environment for a soak of at least 48 hours without new regressions
attributable to the release train, or fall under the safe-delta exception
below. The unsoaked delta — every change not covered by such a soaked
prerelease, whether because no prerelease of the train completed a soak or
because the change landed after the last soaked prerelease — qualifies for
the exception only when it consists solely of documentation, CI, or
release-tooling changes, an urgent security or outage hotfix, or a
combination of these; otherwise the train SHALL soak (again) as a new
prerelease before stable promotion. When promotion relies on the exception,
the exception and its reason SHALL be recorded on the stable release PR
before merge.

When the release train contains Alembic revisions, the maintainer SHALL review
the revisions between the previous stable tag and the release candidate
directly for data-backfill migrations and SHALL estimate their startup impact
against a production-scale dataset before merging the stable release PR.
Generated changelog titles SHALL NOT be treated as sufficient evidence that
the train contains no data backfills.

#### Scenario: beta train is promoted to stable

- **GIVEN** `v1.19.0-beta.2` was published from `main`
- **AND** release-please has prepared the stable release PR for `1.19.0`
- **WHEN** the stable release PR is merged
- **THEN** release-please creates the stable `v1.19.0` release
- **AND** the release publishing workflow publishes stable artifacts for `1.19.0`
- **AND** stable Docker aliases `latest`, `1`, and `1.19` are updated only by the stable release

#### Scenario: stable promotion waits for the beta soak

- **GIVEN** `v1.20.0-beta.1` was published 12 hours ago and is deployed on a
  production-scale environment
- **WHEN** a maintainer considers merging the stable release PR for `1.20.0`
- **THEN** promotion waits until the beta has soaked for at least 48 hours
  without new regressions attributable to the release train

#### Scenario: stable promotion without a soaked beta records an exception

- **GIVEN** no `v1.21.1-beta.N` prerelease has completed a 48-hour soak
- **AND** the entire delta since `v1.21.0` consists of an urgent security
  hotfix and CI changes only
- **WHEN** a maintainer merges the stable release PR for `1.21.1` with the
  exception and its reason recorded on the PR
- **THEN** the promotion is compliant with this requirement

#### Scenario: unrelated unsoaked changes cannot ride a hotfix exception

- **GIVEN** no `v1.22.0-beta.N` prerelease has completed a 48-hour soak
- **AND** the delta since the previous stable release contains an urgent
  hotfix alongside unrelated feature or migration changes
- **WHEN** a maintainer considers promoting `1.22.0` directly to stable
- **THEN** the hotfix exception does not apply to the train
- **AND** the train either soaks as a beta or the hotfix is released
  separately

#### Scenario: changes landing after the soaked beta restart the soak

- **GIVEN** `v1.23.0-beta.1` completed a 48-hour production-scale soak
- **AND** a feature or migration change lands on `main` afterwards, before
  the stable release PR for `1.23.0` is merged
- **WHEN** a maintainer considers promoting `1.23.0` to stable
- **THEN** the post-beta change is part of the unsoaked delta
- **AND** because a feature or migration change is not exception-eligible,
  promotion requires a new soaked prerelease covering it

#### Scenario: data backfills are identified from Alembic revisions

- **GIVEN** the release train adds revisions under `app/db/alembic/versions`
  since the previous stable tag
- **WHEN** the maintainer prepares to merge the stable release PR
- **THEN** they review those revisions directly for data-backfill operations
- **AND** changelog titles alone are not treated as evidence that no backfill
  is present

### Requirement: Stable release promotions guard every release-managed version field

Stable release promotion pull requests SHALL fail CI unless every release-managed version field agrees on the stable version and every field that previously held the prior release train version advances together. The guarded fields SHALL include `pyproject.toml`, `app/__init__.py`, `frontend/package.json`, both Helm chart version fields, and the editable `codex-lb` entry in `uv.lock`.

#### Scenario: release-please stable PR misses uv.lock

- **GIVEN** a beta-tested release train has release-managed files at `1.20.0-beta.3`
- **AND** a release-please stable PR changes `pyproject.toml`, `app/__init__.py`, `frontend/package.json`, and Helm chart versions to `1.20.0`
- **BUT** leaves `uv.lock` at `1.20.0-beta.3`
- **WHEN** CI evaluates the stable release guard
- **THEN** the guard fails before the PR can merge
- **AND** the failure identifies `uv.lock` as a release-managed version field that must be updated

#### Scenario: release-please stable PR updates all release-managed fields

- **GIVEN** a beta-tested release train has release-managed files at `1.20.0-beta.3`
- **WHEN** a release-please stable PR changes all release-managed version fields to `1.20.0`
- **THEN** the stable release guard passes

### Requirement: Failed release publishing withdraws public release metadata

If the Release workflow is triggered by a public GitHub Release event and any required publishing job fails, the workflow SHALL make that GitHub Release draft again before exiting. This prevents `/releases/latest` and dashboard update checks from advertising a version whose PyPI, Docker, or Helm artifacts are incomplete.

#### Scenario: stable release workflow fails before artifacts publish

- **GIVEN** GitHub Release `v1.20.0` was published and triggered the Release workflow
- **AND** the workflow fails before PyPI, Docker, and Helm artifacts are all published
- **WHEN** the failure cleanup job runs
- **THEN** the GitHub Release is changed back to draft
- **AND** the release no longer appears as the public latest release

### Requirement: Fork distribution identity is independent from upstream

The fork SHALL publish its Python distribution as `codexLB-up` while retaining
the `codex-lb` and `codex-lb-db` console commands. Release version preparation
and guards SHALL locate the editable lockfile distribution using the normalized
project name from the same revision's `pyproject.toml`. Generated release
installation commands and the PyPI publishing environment URL SHALL identify
the fork distribution.

#### Scenario: the fork prepares a new beta

- **GIVEN** the project name is `codexLB-up` and its normalized lockfile entry is `codexlb-up`
- **WHEN** beta preparation updates release-managed versions
- **THEN** it updates the fork's editable package entry
- **AND** all version guards accept consistent fork metadata

#### Scenario: release guards compare historical upstream metadata

- **GIVEN** a base revision uses project name `codex-lb`
- **AND** the current revision uses project name `codexLB-up`
- **WHEN** release guards compare version fields
- **THEN** each revision's lockfile package is resolved from its own project metadata
- **AND** a name change cannot hide an inconsistent release version

### Requirement: Fork release tags publish Python packages independently

Tag pushes and manual dispatches SHALL verify release versions and publish
the fork's Python distribution, Docker images, and Helm chart using the fork's
registries. The GitHub Release SHALL publish only after all required channels
succeed. Stable tags SHALL publish stable aliases and a non-prerelease GitHub
Release; prerelease tags SHALL remain prereleases. This flow SHALL NOT require
upstream release-please credentials.

#### Scenario: a beta tag publishes the fork

- **GIVEN** tag `v1.25.0-beta.10` identifies consistent fork version metadata
- **WHEN** the Release workflow completes successfully
- **THEN** PyPI contains `codexLB-up` version `1.25.0b10`
- **AND** GitHub contains a prerelease with wheel and source distribution
- **AND** the installation instructions select the fork distribution

#### Scenario: a stable tag publishes the complete fork release

- **GIVEN** tag `v1.25.0` identifies consistent fork version metadata
- **WHEN** the Release workflow completes successfully
- **THEN** PyPI contains `codexLB-up` version `1.25.0`
- **AND** GHCR contains the fork image for Linux amd64 and arm64 with a `latest` alias
- **AND** the Helm chart defaults to the fork image
- **AND** GitHub contains a stable release with English installation instructions

### Requirement: Fork CI follows the default branch

The fork SHALL use `codexLB-up` as its default branch and SHALL run CI and
release guards on pushes to that branch.

#### Scenario: default branch receives a commit

- **GIVEN** `codexLB-up` is the repository default branch
- **WHEN** a new commit is pushed to that branch
- **THEN** the CI and release guard workflows are eligible to run

### Requirement: Release smoke checks tolerate bounded startup connection errors

The release container readiness probe SHALL retry transient connection errors,
including connection resets, within a bounded startup window. A failed readiness
probe SHALL fail the smoke check, report container logs, remove the temporary
container, and prevent subsequent in-container validation from running.

#### Scenario: the listening socket resets a request during startup

- **GIVEN** the release image has been pulled and its container is starting
- **AND** an initial readiness request is reset by the peer
- **WHEN** a later request succeeds within the startup window
- **THEN** the smoke check continues with its application and native-worker checks
- **AND** removes the temporary container when validation finishes

#### Scenario: readiness cannot be established

- **GIVEN** a temporary release container has been created
- **WHEN** the readiness probe exhausts its retry budget
- **THEN** the smoke check exits unsuccessfully
- **AND** prints container logs and removes the container
- **AND** does not execute the remaining validation commands

### Requirement: Release containers pass startup smoke checks

Published container images SHALL be smoke-tested for each released architecture
before GitHub release metadata is published. Checks SHALL verify the application
version, bundled native egress executable, startup migrations, health endpoint,
and bundled dashboard. Failed container checks SHALL fail the release workflow.

#### Scenario: a released container starts with a fresh database

- **GIVEN** a built fork image for a released architecture
- **WHEN** the container starts with an isolated empty data directory
- **THEN** its health endpoint and dashboard become available
- **AND** its application version matches the release tag
- **AND** its native egress executable is present and runnable

### Requirement: Original beta.9 container upgrade compatibility

The distribution SHALL verify the upgrade from the original `codex-lb==1.25.0b9`
Docker image using an immutable source image reference and disposable SQLite data
created by that source image. The target image SHALL start through its normal
entrypoint with the same data mount and encryption key. The verification SHALL
cover encrypted account credentials, API keys and their account assignments,
dashboard authentication and settings, usage history, and request history. The
verification SHALL fail on data loss, unreadable credentials, schema drift, or
unhealthy startup. It SHALL also verify a subsequent restart. CI and release
image promotion SHALL require this check to pass.

#### Scenario: Replace the original image while preserving existing data

- **GIVEN** the pinned original beta.9 image has created a populated SQLite volume
- **WHEN** the target image starts with that volume using the existing migration path
- **THEN** the original records and encryption key are preserved and credentials remain decryptable
- **AND** schema checks and application readiness succeed before and after restart
- **AND** the upgrade does not change the database engine

### Requirement: Single-container upgrade instructions

The distribution SHALL document a single-container upgrade that preserves the
existing mounts, environment, published ports, and networks. The instructions
SHALL require a consistent backup of existing data and the encryption key before
cutover, explain that normal startup may update the existing database schema,
and provide rollback using the old image and pre-upgrade backup. An operator
prohibiting schema changes SHALL be able to keep startup migrations disabled;
the instructions SHALL explain that incompatible schemas then prevent startup.

#### Scenario: Existing Docker deployment switches distributions

- **GIVEN** an operator runs the original beta.9 image through `docker run`
- **WHEN** the operator follows the upgrade instructions
- **THEN** only the application image is replaced and the previous configuration and persistent data are retained
- **AND** a backup made before schema updates is available for rollback
- **AND** no PostgreSQL major-version conversion is required or started

#### Scenario: Upgrade an installation with existing API keys to 1.28.0

- **GIVEN** a 1.27.13 installation with configured key limits and an existing global recording policy
- **WHEN** the operator reads the 1.28.0 maintenance steps before switching images
- **THEN** the guide identifies both migrations, the default-off key policies and the preserved global setting
- **AND** it explains how to verify counters and recording scope after restart and how to restore the matching backup
- **AND** it distinguishes file retention from recording and the short-lived proofs used for quota recovery

### Requirement: Packaged Helm release artifact is required

The release workflow SHALL upload the packaged Helm chart even when its selected
path is inside a hidden build directory. A missing chart file SHALL fail the
upload job. The GitHub Release SHALL contain the chart archive and its SHA-256
checksum alongside the Python distribution artifacts.

#### Scenario: Chart package is written inside a hidden directory

- **GIVEN** Helm packaging creates the versioned chart archive in `.helm-pkg`
- **WHEN** the workflow uploads its chart artifact
- **THEN** the selected archive is included and can be downloaded by the release job
- **AND** absence of the archive fails the upload rather than producing a successful empty job

### Requirement: Release checks isolate executable platform manifests

The release workflow SHALL resolve the built immutable image index to exactly
one executable child manifest for each required architecture, linux/amd64 and
linux/arm64. Attestation manifests SHALL NOT be selected as executable images.
Missing or ambiguous required platforms or malformed manifest digests SHALL
fail resolution. Startup smoke checks SHALL pull and run each architecture by
its distinct immutable child reference. The original beta.9 upgrade and existing
image vulnerability gates SHALL use the resolved amd64 child. Alias promotion
SHALL retain the original multiarchitecture index after all required gates pass.

#### Scenario: Both architectures are resolved from one index

- **GIVEN** a built image index contains amd64, arm64, and attestation descriptors
- **WHEN** release checks resolve executable platform references
- **THEN** each smoke check pulls and runs its matching immutable child manifest
- **AND** the amd64 upgrade and vulnerability gates use the same resolved amd64 child
- **AND** promotion retains both architectures and attestations in the parent index

#### Scenario: A required platform cannot be resolved uniquely

- **GIVEN** an image index lacks a required architecture or has ambiguous executable descriptors
- **WHEN** release checks resolve executable platform references
- **THEN** resolution fails before container checks and release promotion

### Requirement: Release runtime checks use native architecture runners

Each executable release architecture SHALL pass startup smoke checks on a runner
with the same native CPU architecture. Both native checks SHALL succeed before
image upgrade validation, vulnerability gates, alias promotion, PyPI publication,
and GitHub Release creation can proceed. Runtime smoke assertions and bounded
readiness waits SHALL remain enforced on both architectures.

#### Scenario: Native ARM64 startup is verified independently

- **GIVEN** the release build has produced both immutable executable manifests
- **WHEN** amd64 and arm64 startup checks run
- **THEN** amd64 runs on an x64 runner and arm64 runs on an ARM64 runner
- **AND** failure of either architecture prevents image promotion and final publication

### Requirement: Explicit prerelease rebuild can omit PyPI

A manually dispatched prerelease publication MAY explicitly skip PyPI upload.
For a stable release the fork MAY accept this option only on manual dispatch after verifying that the same tag already has a public stable GitHub Release. Normal
publication MUST continue to require PyPI success. An explicitly skipped PyPI
job MUST permit GitHub publication only after Docker, Helm, metadata
and their build and verification dependencies succeed. Release instructions
MUST omit PyPI installation commands when that publication was skipped.

#### Scenario: Withdrawn prerelease is rebuilt for container users

- **GIVEN** a manual dispatch explicitly skips PyPI for a prerelease tag
- **WHEN** all required artifact and runtime checks succeed
- **THEN** Docker, Helm and GitHub prerelease artifacts are published
- **AND** no Python distribution is uploaded to PyPI or advertised as uploaded

#### Scenario: First stable publication requires PyPI

- **WHEN** a manual dispatch requests skipping PyPI for a stable tag without a matching published stable release in the fork
- **THEN** release metadata validation fails before publication

#### Scenario: An existing stable fork release is reissued

- **GIVEN** the fork has a public stable GitHub Release for the exact tag
- **WHEN** a maintainer dispatches a rebuild with PyPI explicitly skipped
- **THEN** the wheel, source distribution, Helm chart and verified multi-platform image are rebuilt from the tag
- **AND** the versioned image and chart are published after image verification succeeds
- **AND** the release page gives an install command for its GitHub-hosted wheel

#### Scenario: Ordinary release retains its publication gate

- **WHEN** a publication does not explicitly skip PyPI
- **THEN** GitHub Release creation still requires successful PyPI publication

### Requirement: Release notes credit the contributors to the published version

GitHub release notes MUST preserve handwritten upgrade instructions and include the pull request authors and first contributions reported by GitHub for the selected release range. The workflow MUST credit registered co-authors identified by GitHub noreply addresses in commit trailers from that range. It MUST NOT publish trailer names, email addresses or executable input from pull request titles.

#### Scenario: A maintainer writes a custom upgrade guide

- **WHEN** GitHub supplies pull request and first-contribution entries for a release with a handwritten guide
- **THEN** the guide appears first, followed by contributor credits and the installation commands
- **AND** an existing link to the same comparison is not repeated

#### Scenario: A maintainer incorporates a contributor's work

- **WHEN** a released commit identifies a registered contributor in a Co-authored-by trailer
- **THEN** the notes link the contributor's public GitHub login to the commit
- **AND** a repeated trailer on the same commit produces only one credit
- **AND** unreleased branches and commits already included in the previous tag supply no credits

#### Scenario: A co-author's numeric GitHub ID conflicts with the registered login

- **WHEN** a noreply address and the registered GitHub avatar URL identify different numeric user IDs for the same login
- **THEN** the renderer MUST skip that trailer and issue a fixed warning containing no trailer content
- **AND** it MUST accept a registered login when either numeric ID is unavailable

#### Scenario: GitHub changes the generated pull request format

- **WHEN** generated notes contain pull request links for this repository but no recognized change entries
- **THEN** the renderer MUST issue a fixed warning containing no generated text
- **AND** it MUST recognize this repository's links regardless of letter case

#### Scenario: Generated notes have no handwritten introduction

- **WHEN** a release has no handwritten notes
- **THEN** GitHub's pull request entries and first contributions still appear
- **AND** the release retains a single installation section

#### Scenario: GitHub cannot generate the pull request list

- **WHEN** the notes API fails and a handwritten guide exists
- **THEN** the workflow warns the maintainer and keeps the guide and locally verifiable co-author credits

#### Scenario: An older release is rebuilt

- **WHEN** the selected tag predates the notes renderer
- **THEN** the workflow MUST retain the tag's original handwritten or generated notes
- **AND** a non-release tag MUST NOT become the comparison boundary

### Requirement: Release installation commands select the published artifacts

For each GitHub Release, the generated install commands SHALL select the fork's Docker image and Helm chart at the exact release version. When Python packages are published, the uvx command SHALL pin the distribution to the PEP 440 version supplied by release metadata. A prerelease that skips PyPI SHALL omit the Python command. A stable fork rebuild that skips PyPI SHALL link the wheel from that GitHub Release.

#### Scenario: Install from a stable release page after a newer release appears

- **GIVEN** a stable release with tag `v1.27.0` and published Python packages
- **WHEN** a reader follows the installation commands from that release
- **THEN** the Python requirement is `codexLB-up==1.27.0`
- **AND** the image and Helm chart use `1.27.0`

#### Scenario: Install from a prerelease page

- **GIVEN** a release with tag `v1.27.0-beta.1`
- **WHEN** the release notes are generated
- **THEN** Docker and Helm select `1.27.0-beta.1`
- **AND** Helm permits prerelease versions
- **AND** the notes include `codexLB-up==1.27.0b1` only when PyPI publication was enabled

### Requirement: Release image builds refresh selected base tags

CI and release container builds SHALL pull their selected base-image tags before building. They SHALL retain frozen Python, frontend, and Rust dependency resolution and the existing container, upgrade, and vulnerability gates.

#### Scenario: A maintained base tag receives an update

- **GIVEN** a selected maintained base-image tag has a newer registry manifest
- **WHEN** CI or the release workflow builds the application image
- **THEN** the build resolves the current manifest for that selected tag
- **AND** publication still requires the existing runtime and vulnerability checks

### Requirement: Dependency refreshes preserve release reproducibility

A refresh MUST synchronize changed package and toolchain pins with their generated locks and build inputs. The release MUST retain native container checks, the supported database upgrade path and the vulnerability gate.

#### Scenario: Updating application and image dependencies

- **WHEN** the release advances build dependencies
- **THEN** frozen installs use the checked-in resolutions
- **AND** container publication still checks both supported architectures and upgrade compatibility

#### Scenario: Refreshing the native egress worker

- **WHEN** a release updates the native worker dependency graph
- **THEN** a locked build retains the configured native trust roots, proxy support and WebSocket compression
- **AND** building and testing the workspace with the pinned Rust toolchain leaves `Cargo.lock` unchanged

### Requirement: PostgreSQL upgrade helper updates preserve supported platforms

The opt-in Compose PostgreSQL upgrade service MUST pin the selected PostgreSQL major by a verified image index digest. An image refresh MUST preserve the supported Linux amd64 and arm64 targets and keep the existing database volume layout intact.

#### Scenario: Refresh the optional PostgreSQL upgrade image
- **WHEN** a patch release refreshes the opt-in upgrade helper
- **THEN** the pinned index resolves to both Linux architectures and the ordinary PostgreSQL service continues using its existing major and data volume

### Requirement: Container builds refresh distribution packages independently of tag changes

CI and release builds MUST run Debian and Alpine package upgrades for the selected Python, Rust and Bun bases, even with unchanged image digests. They MUST retain frozen application dependencies and the existing publication checks.

#### Scenario: Security updates arrive between builds of an unchanged base image

- **GIVEN** cached layers from an earlier build
- **WHEN** CI or release builds the standard image or CI tests the distroless image
- **THEN** each named package upgrade stage executes again
- **AND** the compiler and dependency cache mounts remain available

#### Scenario: Development uses the standalone Bun build

- **WHEN** a developer rebuilds the Compose frontend without cache
- **THEN** Alpine packages are upgraded before installing the frozen frontend dependencies

### Requirement: Consistent dashboard build toolchain

Both Linux image builds, the Compose frontend, CI and the release workflow MUST use the Bun version declared in the frontend package manifest. The checked-in Bun lock and the generated Nix dependency expression MUST describe the same frontend dependencies.

#### Scenario: Refreshing the frontend dependency graph

- **WHEN** the project updates the Bun version or its resolved packages
- **THEN** the CI and release jobs and both container recipes use the declared version
- **AND** a frozen installation followed by `bun run generate:bun-nix` leaves the committed lock and Nix expression unchanged

### Requirement: Rust compiler pins stay aligned across distribution paths

The CI compiler installation, dependency audit and both Linux image builds MUST use the Rust version in `rust-toolchain.toml`.

#### Scenario: Refresh the pinned toolchain

- **WHEN** the release updates the Rust compiler
- **THEN** the CI installer and audit select the same version as the workspace
- **AND** the standard and distroless images build the native worker with that version
