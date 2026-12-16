## MODIFIED Requirements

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

## ADDED Requirements

### Requirement: Client configuration examples

Client examples SHALL reference published model IDs. The OpenCode example
MUST isolate the proxy from the built-in OpenAI provider, use an environment
variable for the key, and send Responses requests. The Persistent picker entry
MUST transmit the supported Astra model ID and distinguish a proxy mode
selection from client orchestration.

#### Scenario: Choosing a model-specific effort

- **WHEN** a user selects a reasoning variant on a base model
- **THEN** available choices match its bundled effort list
- **AND** the selected variant keeps the detailed reasoning summary

#### Scenario: Selecting the Max alias

- **WHEN** the user selects the codexLB Max entry in OpenCode
- **THEN** the request targets `gpt-6.3-astra` with fixed effort `max` and no service tier override

#### Scenario: Selecting the Persistent alias

- **WHEN** the user selects the codexLB Persistent entry in OpenCode
- **THEN** the request targets `gpt-6.3-astra` with `reasoning.effort` set to `persistent`
- **AND** the guide explains the limits of the mode
