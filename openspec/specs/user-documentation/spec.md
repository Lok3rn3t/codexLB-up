# user-documentation Specification

## Purpose
Contracts for user-facing documentation: the published mkdocs-material site (strict builds, deploy from `codexLB-up`, spec backlinks on behavior pages) and the entry-point documents — a README that stays a quickstart and a fully commented, zero-drift `.env.example` — so detailed material lives on the docs site instead of re-growing the README. OpenSpec remains the normative SSOT; docs pages render behavior, they do not define it.

## Requirements

### Requirement: Documentation site builds strictly and deploys from main

The repository SHALL publish a strict MkDocs Material site at
https://lok3rn3t.github.io/codexLB-up/ from `docs/` on the main development
branch `codexLB-up`. Pull requests changing site inputs SHALL run
`mkdocs build --strict`. Only non-pull-request runs on that branch MAY upload
the Pages artifact and deploy it. Only the deploy job SHALL have Pages write
and OIDC permissions. Deployments MUST NOT be cancelled in flight.

#### Scenario: Project identity

- **WHEN** a reader opens the site
- **THEN** it identifies the independent fork and links to the original repository and documentation

#### Scenario: PR with a broken internal docs link fails the build

- **WHEN** a pull request introduces a broken internal page or anchor
- **THEN** the strict build fails and there is no deployment

#### Scenario: Push to main deploys the site

- **WHEN** documentation inputs change on `codexLB-up` and the strict build succeeds
- **THEN** the workflow deploys to `github-pages` with project-relative assets
- **AND** edit links and specification links target the fork

### Requirement: Docs pages link their governing OpenSpec capability

OpenSpec remains the normative source of truth. Every docs page that documents spec-governed behavior SHALL carry a link to the governing `openspec/specs/<capability>/` location on GitHub, and docs pages MUST NOT introduce requirements or behavior claims absent from OpenSpec.

#### Scenario: Behavior page carries a spec link

- **WHEN** a reader opens a docs page describing spec-governed behavior (e.g. routing strategies)
- **THEN** the page contains a link to the governing capability under `openspec/specs/` on GitHub

### Requirement: README stays a quickstart

The README SHALL keep the original quick start, feature summary, contributor
table and its `ALL-CONTRIBUTORS-LIST` markers. It MUST include synthetic
dashboard screenshots, one inline Codex CLI setup, links to other clients,
configuration, data and development notes. Operational runbooks SHALL stay on
the documentation site. Both READMEs MUST link to the canonical English site.

#### Scenario: Moved content is reachable from the README

- **WHEN** a reader looks for content removed from the README (e.g. the Postgres 16→18 upgrade runbook)
- **THEN** the README links to the documentation site where that content now lives

#### Scenario: Contributors block survives the diet

- **WHEN** the contributors table is updated
- **THEN** the existing contributors and their upstream work remain credited alongside fork contributions

### Requirement: .env.example is a commented zero-drift sample

`.env.example` SHALL contain only commented-out values, SHALL NOT state values that contradict the code defaults in `app/core/config/settings.py`, and SHALL retain the commented `# CODEX_LB_LEADER_ELECTION_ENABLED=false` single-instance escape hatch. Copying the file verbatim MUST yield the same behavior as running with no configuration.

#### Scenario: Copying the sample changes nothing

- **GIVEN** a fresh install
- **WHEN** the operator copies `.env.example` to `.env.local` without uncommenting anything
- **THEN** the application starts with identical effective settings to a no-.env install
- **AND** leader election remains enabled

#### Scenario: Leader-election escape hatch stays documented

- **WHEN** `.env.example` is read
- **THEN** it contains the commented line `# CODEX_LB_LEADER_ELECTION_ENABLED=false`
- **AND** no active (uncommented) assignment disables leader election

### Requirement: Generated settings reference stays in sync with the code

The documentation site SHALL include a settings reference page
(`docs/reference/settings.md`) generated from `Settings.model_fields` by
`scripts/generate_settings_reference.py`. The repository SHALL include the
generated page so strict builds work offline. CI unit tests MUST enforce
regeneration, the settings count limit and the defaults in `.env.example`.

#### Scenario: Settings reference contents
- **WHEN** the reference is generated
- **THEN** each setting appears by functional area with its `CODEX_LB_` name or ordered validation aliases, type and default
- **AND** environment-derived defaults appear symbolically
- **AND** the page explains bare `PORT`, bootstrap variable `CODEX_LB_ENV_FILE` and startup guard `CODEX_LB_WORKERS_PER_INSTANCE`
- **AND** the startup guard and third-party or POSIX variables read by the launcher, libraries or frozen migrations remain outside the settings count

#### Scenario: Example defaults match the code
- **WHEN** an uncommented `.env.example` assignment differs from its code default
- **THEN** the unit tests fail

#### Scenario: Settings change without regeneration fails CI
- **GIVEN** a change to `Settings` fields in `app/core/config/settings.py`
- **WHEN** the unit test suite runs without regenerating `docs/reference/settings.md`
- **THEN** the regenerate-and-diff test fails until the page is regenerated and committed

#### Scenario: Reference page is reachable and generated
- **WHEN** a reader opens the published settings reference page
- **THEN** it is in the site navigation and linked from the Configuration page
- **AND** it identifies itself as generated from `scripts/generate_settings_reference.py`
- **AND** it links the owning OpenSpec capability

#### Scenario: Settings surface growth trips the ratchet
- **WHEN** the number of `Settings` fields exceeds the ratchet value
- **THEN** the ratchet unit test fails, forcing a simplicity-budget discussion before the surface grows
- **AND** the settings count limit can only decrease without a simplicity-budget decision

#### Scenario: Aliased setting renders every env name
- **WHEN** a setting is declared with validation aliases (for example `forwarded_allow_ips`)
- **THEN** the reference row shows the primary env name and each alias
- **AND** an operator can find the setting by either name

#### Scenario: Process-level conventions are documented but not settings
- **WHEN** codex-lb honors an environment variable that is a third-party or POSIX convention
- **THEN** the reference lists it in the process-level section with its consumer
- **AND** it is not counted toward the settings ratchet

#### Scenario: Removed names are listed without a deprecated-alias section

- **WHEN** the reference page is regenerated
- **THEN** its "Removed" section lists exactly the names in `_REMOVED_SETTINGS`
- **AND** the page has no deprecated-env-alias list

### Requirement: Client configuration examples

Client examples SHALL reference published model IDs. The OpenCode example
MUST isolate the proxy from the built-in OpenAI provider, use an environment
variable for the key, and send Responses requests. Base model defaults and
variants SHALL use fixed efforts. The example MUST NOT send literal
`ultra` or `persistent` values as reasoning efforts.

#### Scenario: Choosing a model-specific effort

- **WHEN** a user selects a reasoning variant on a base model
- **THEN** available choices are the supported subset of `low`, `medium`, `high`, `xhigh` and `max`
- **AND** the selected variant keeps the detailed reasoning summary

#### Scenario: Selecting the Max alias

- **WHEN** a user looks for the former Max alias in the model picker
- **THEN** the example offers Max as a variant on the base model only

#### Scenario: Selecting Max on GPT-6.3 Astra

- **WHEN** a user selects `codexlb/gpt-6.3-astra#max` in OpenCode
- **THEN** the Responses request targets `gpt-6.3-astra` with fixed effort `max` and no service tier override

#### Scenario: Selecting the Persistent alias

- **WHEN** a user selects the dedicated GPT-6.3 Astra Persistent profile
- **THEN** the request targets `gpt-6.3-astra` with `reasoning.effort` set to `disabled` and no service tier override
- **AND** the guide explains that OpenCode does not provide the Codex continuation loop through this setting

### Requirement: Client examples isolate proxy credentials

The published Codex, OpenCode, OpenClaw, Hermes and Python SDK examples MUST use
the documented Responses transport. Examples for a protected proxy SHALL read
the proxy API key from `CODEX_LB_API_KEY`. The Codex examples MUST NOT opt into
forwarding credentials from OpenAI sign-in.

#### Scenario: Setting up an ordinary Codex provider

- **WHEN** a user follows the quick start or downloads the Codex example
- **THEN** both select the same ordinary model, provider and effort
- **AND** the ordinary provider has no required-capability header
- **AND** the separate named profile continues to require its own proxy key

#### Scenario: Using the compatible API

- **WHEN** a user selects a model from the OpenCode, OpenClaw, Hermes or Python SDK guide
- **THEN** the configured provider targets the v1 Responses endpoint
- **AND** the documented default context budget, when specified, matches the bundled catalog
