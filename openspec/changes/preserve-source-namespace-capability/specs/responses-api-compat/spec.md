## ADDED Requirements

### Requirement: Multi-agent source metadata enables collaboration namespace tools

A source model with a nonblank string `multi_agent_version` SHALL declare support for `namespace` tools. The existing capability filter SHALL preserve those tools and their matching choices on every source-routed Responses route. Missing, blank, or non-string versions SHALL NOT imply namespace support.

#### Scenario: Advertised collaboration survives forwarding

- **GIVEN** a model advertises `multi_agent_version: "v2"`
- **WHEN** a request reaches either public Responses route, including trailing-slash forms
- **THEN** namespace tools, matching tool choices, and parallel-tool settings are preserved
- **AND** unrelated unsupported hosted tools are still removed

#### Scenario: Invalid metadata does not opt in

- **WHEN** a model's multi-agent version is absent, whitespace, numeric, or boolean
- **THEN** namespace tools remain unsupported unless an explicit tool capability enables them
