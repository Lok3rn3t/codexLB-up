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
MUST use the `openai` provider with the proxy's v1 base URL and
`CODEX_LB_API_KEY`. It SHALL leave the Responses transport to OpenCode.
The guide SHALL explain how to isolate the proxy from stored OpenAI
credentials. The example MUST NOT send literal
`ultra` or `persistent` values as reasoning efforts.

#### Scenario: Using a separate OpenCode configuration

- **WHEN** a reader already uses a direct OpenAI account
- **THEN** the guide provides a separate configuration and data directory for the proxy
- **AND** it explains that the built-in OpenAI catalog shares the configured endpoint

#### Scenario: Identifying proxy models in the picker

- **WHEN** a reader opens the OpenCode model picker
- **THEN** each model named in the example has a single ` LB` suffix
- **AND** the suffix does not change model IDs or variant IDs

#### Scenario: Choosing a fixed effort

- **WHEN** a reader starts a new chat with a base model
- **THEN** its configured default is a fixed effort supported by that model
- **AND** the example lists each supported fixed variant from `low`, `medium`, `high`, `xhigh` and `max` in that order
- **AND** each variant requests its matching effort and a detailed reasoning summary

#### Scenario: Selecting Max on GPT-6.3 Astra

- **WHEN** a user selects `openai/gpt-6.3-astra#max` in OpenCode
- **THEN** the request targets `gpt-6.3-astra` with effort `max` and no service tier override
- **AND** the picker has no separate Max alias

#### Scenario: Selecting Persistent on GPT-6.3 Astra

- **WHEN** a user selects the dedicated GPT-6.3 Astra Persistent profile and its `persistent` variant
- **THEN** the example maps it to `gpt-6.3-astra` with effort `disabled`, automatic reasoning summaries and encrypted reasoning content
- **AND** the guide identifies the OpenCode variant that activates session instructions and time reminders
- **AND** it distinguishes the active variant from the display of reasoning summaries

### Requirement: Client examples isolate proxy credentials

The published Codex, OpenCode, OpenClaw, Hermes and Python SDK examples MUST use
the documented Responses transport. Examples for a protected proxy SHALL read
the proxy API key from `CODEX_LB_API_KEY`. The signed-in Codex example MUST
identify the proxy as trusted and explain that it can receive the user's
OpenAI credential.

#### Scenario: Setting up an ordinary Codex provider

- **WHEN** a user follows the quick start or downloads the Codex example
- **THEN** both select `gpt-6-astra` with `xhigh` effort and the `codex-lb` provider named `openai`
- **AND** the signed-in example enables `requires_openai_auth`, WebSockets, standalone web search and `features.api_key_model_discovery`
- **AND** the provider's `model_catalog_url` appends `/models` to the loopback Codex `base_url`
- **AND** the ordinary provider has no required-capability header
- **AND** the separate named profile continues to require its own proxy key

#### Scenario: Connecting to a protected Codex proxy

- **WHEN** a user follows the proxy API key instructions
- **THEN** the provider uses `env_key = "CODEX_LB_API_KEY"` with `requires_openai_auth = false`
- **AND** model discovery uses the same trusted origin as the Responses endpoint

#### Scenario: Using the compatible API

- **WHEN** a user selects a model from the OpenCode, OpenClaw, Hermes or Python SDK guide
- **THEN** the configured provider targets the v1 Responses endpoint
- **AND** the documented default context budget, when specified, matches the bundled catalog
