## ADDED Requirements

### Requirement: Native and dashboard catalogs preserve supported Codex modes

The generated catalog, native catalog, compatibility model list and dashboard MUST preserve advertised Persistent levels and defaults. Offline generation MUST preserve the published Persistent instructions and turn budget for an eligible public model while excluding unrelated prompt fields. Live discovery MUST remain authoritative.

#### Scenario: Cold startup

- **WHEN** the official GPT-6.3 Astra entry includes Persistent and a turn budget
- **THEN** native clients receive the level, budget, clock capability and mode-specific instructions
- **AND** models without the capability do not gain it

#### Scenario: Live refresh

- **WHEN** a fetched model supplies its own mode configuration
- **THEN** the registry serves the fetched configuration

## MODIFIED Requirements

### Requirement: The unsupported-effort rewrite is undone for source-routed requests

Enforcement MUST normalize unsupported efforts and return the trimmed, lowercased, post-policy selection. Restoration MUST depend on the selected source and its declared reasoning support, never on registry membership. The proxy MUST keep subscription fallbacks for missing models and WebSockets. Mode aliases MUST remain lowered, including when a source advertises Ultra or Persistent.

#### Scenario: A source that declared the effort receives it unchanged

- **GIVEN** a source model declaring `["minimal", "low", "high"]`
- **AND** a request for that model with `reasoning.effort` of `minimal`
- **WHEN** the request is routed to the source
- **THEN** the source receives `minimal`

#### Scenario: A source that did not declare the effort keeps the safe value

- **GIVEN** a source model declaring `["low", "high"]`
- **AND** a request for that model with `reasoning.effort` of `minimal`
- **WHEN** the request is routed to the source
- **THEN** the source receives the rewritten effort

#### Scenario: A source declaring ultra still receives the max alias

- **GIVEN** a source model declaring `["ultra", "max"]`
- **AND** a request for that model with `reasoning.effort` of `ultra`
- **WHEN** the request is routed to the source
- **THEN** the source receives `max`

#### Scenario: A source without levels shares a subscription slug

- **GIVEN** an enabled source using the Astra slug with reasoning enabled and no declared levels
- **WHEN** the source receives an Ultra request
- **THEN** it keeps the legacy max fallback for unknown capabilities
- **AND** it never inherits the subscription's multi-agent effort

#### Scenario: Subscription requests keep the workaround

- **GIVEN** a request with `reasoning.effort` of `minimal` that is not routed to
  a model source, including one whose model is absent from a populated registry
  snapshot
- **WHEN** the request is forwarded
- **THEN** the effort is rewritten to the model's lowest supported effort

#### Scenario: WebSocket requests keep the workaround

- **GIVEN** a WebSocket Responses request with `reasoning.effort` of `minimal`
- **WHEN** the request is forwarded
- **THEN** the effort is rewritten, because the WebSocket transport never
  reaches a model source

#### Scenario: An enforced effort is not resurrected by restoration

- **GIVEN** an API key that enforces a reasoning effort
- **AND** a request for a source model that declares the client's original effort
- **WHEN** the request is routed to the source
- **THEN** the source receives the enforced effort
