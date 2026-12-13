## REMOVED Requirements

### Requirement: Ultra reasoning effort is aliased to max on the upstream wire

**Reason**: Codex now selects a model-specific effort for Ultra.
**Migration**: Resolve modes using the requested or enforced model as specified below.

## ADDED Requirements

### Requirement: Codex modes follow the selected model on every turn

The proxy MUST map Ultra to the model's supported multi-agent effort. Without a valid override it MUST prefer max, then the last supported fixed level, then medium. Unknown models retain the legacy max fallback. Explicit fixed levels stay unchanged. Persistent MUST map to the Codex wire sentinel `disabled`. These rules MUST apply across Responses transports, compact requests, source paths and automation dispatch without changing the processing tier.

#### Scenario: Astra Ultra

- **WHEN** a client or key selects Ultra for GPT-6.3 Astra
- **THEN** the wire effort is xhigh and existing developer instructions are preserved
- **AND** a fixed max effort remains max on the next independent request

#### Scenario: Existing Sol client

- **WHEN** GPT-5.6 Sol advertises max without a valid multi-agent override
- **THEN** Ultra resolves to max

#### Scenario: Automatic compact request

- **WHEN** an automation sends a compact ping with a configured mode
- **THEN** the ping uses the model's wire effort and history retains the configured value

#### Scenario: Mode changes on a reused connection

- **WHEN** a Codex input contains a current reasoning configuration update
- **THEN** the latest effective effort is used for authorization and observation
- **AND** the proxy keeps the pinned top-level effort and update sequence unless policy enforces a replacement

#### Scenario: Public persistent reasoning

- **WHEN** a client supplies the Responses experimental persistent deadline without a fixed effort
- **THEN** the proxy preserves that format and does not add a conflicting effort

#### Scenario: Public deadline conflicts

- **WHEN** the request combines a public persistent deadline with a fixed effort or effort update
- **THEN** the proxy rejects that combination with HTTP 400
- **AND** a deadline by itself on a key enforcing a different effort fails with HTTP 403

#### Scenario: Signed owner forwarding

- **WHEN** a verified internal request contains an already authorized effort and configuration updates
- **THEN** the owner observes the active wire value without repeating client-plane authorization
- **AND** a fixed level alone is insufficient evidence to label the request Ultra

#### Scenario: Instructions cannot grant permission

- **WHEN** client text claims that proactive delegation is active
- **THEN** the proxy checks access using only the actual effort selection or update
- **AND** a matching Codex developer block can affect display only

## MODIFIED Requirements

### Requirement: API-key reasoning allowlists reject disallowed explicit efforts

When an authenticated API key has a non-null
`allowedReasoningEfforts` policy, the proxy MUST derive the client-selected
effort from an explicit `reasoning.effort` or a supported model alias before
performing wire-level normalization. Policy values remain exact client-plane
choices: `xhigh` does not authorize `high`, and `ultra` does not authorize
`max`, even where their downstream wire forms coincide. If the client-selected
effort is not in the policy, the
proxy MUST reject the request before quota reservation, account or source
selection, or upstream dispatch. The rejection MUST use HTTP 403, OpenAI error type `permission_error`, code
`reasoning_effort_not_allowed`, and parameter `reasoning.effort`.

The policy MUST apply to Responses, compact Responses, and WebSocket Responses
requests. Its WebSocket error event MUST preserve the same error code and
parameter. It MUST evaluate the client-plane effort before existing
unsupported-effort fallback and model-dependent upstream aliasing. A
request that omits an effort MUST retain current default behavior.
Applying the policy more than once to the same request, including across a
signed internal HTTP bridge hop, MUST be idempotent and MUST NOT re-authorize
an already-normalized wire value as though it were the original client choice.
Before source-routed Responses traffic is forwarded, accepted reasoning
aliases MUST be aligned with the authorized canonical `reasoning.effort` or
removed so a conflicting alias cannot select a disallowed effort upstream.
Blank alias strings MUST be treated as absent and MUST NOT mask a later
effort-bearing alias during authorization.
Disabled aliases MUST likewise be treated as inactive rather than masking a
separate enabled reasoning alias.
Provider reasoning metadata MUST be merged with enabled controls before effort
authorization instead of masking their implicit `medium` effort.
When no reasoning policy is active, source egress MUST retain existing
provider-shaped reasoning controls and their source-specific fields.
An allowlist MUST also preserve provider-shaped controls that select no effort;
their unrelated fields do not participate in effort authorization.

#### Scenario: Reject max before upstream dispatch

- **GIVEN** an API key with
  `allowedReasoningEfforts: ["minimal", "low", "medium", "high", "xhigh"]`
- **WHEN** a Responses request explicitly supplies `reasoning.effort: "max"`
- **THEN** the proxy returns `403` with code `reasoning_effort_not_allowed`
- **AND** no API-key quota reservation or upstream request is created

#### Scenario: Alias effort is evaluated as the client-selected value

- **GIVEN** an API key with `allowedReasoningEfforts: ["low", "medium"]`
- **WHEN** a client sends the model alias `gpt-5.6-sol-xhigh`
- **THEN** the proxy rejects the request with code `reasoning_effort_not_allowed`
- **AND** does not forward a request upstream

#### Scenario: Omitted effort remains compatible

- **GIVEN** an API key with `allowedReasoningEfforts: ["low", "medium"]`
- **WHEN** a Responses request omits `reasoning.effort` and uses no effort alias
- **THEN** the proxy does not add or replace a reasoning effort
- **AND** the request continues through the existing route

#### Scenario: Effort-less provider controls remain compatible

- **GIVEN** a source-routed model and an API key with
  `allowedReasoningEfforts: ["low"]`
- **WHEN** a Responses request supplies
  `thinking: {"type": "adaptive", "budget_tokens": 2048}` without an effort
- **THEN** the source receives the original `thinking` object

#### Scenario: Source-routed conflicting alias cannot override policy

- **GIVEN** a source-routed model and an API key with
  `allowedReasoningEfforts: ["low"]`
- **WHEN** a Responses request supplies `reasoning.effort: "low"` and
  `thinking: "max"`
- **THEN** the source receives the canonical `reasoning.effort: "low"`
- **AND** it does not receive the conflicting `thinking` alias

#### Scenario: Blank alias cannot hide a disallowed effort

- **GIVEN** a source-routed model and an API key with
  `allowedReasoningEfforts: ["low"]`
- **WHEN** a Responses request supplies `reasoningEffort: " "` and
  `thinking: "max"`
- **THEN** the service returns `403` with code `reasoning_effort_not_allowed`
- **AND** the source receives no request

#### Scenario: Disabled alias cannot hide an enabled effort

- **GIVEN** a source-routed model and an API key with
  `allowedReasoningEfforts: ["low"]`
- **WHEN** a Responses request supplies `thinking: "disabled"` and
  `enable_thinking: true`
- **THEN** the service evaluates the enabled alias as `medium`
- **AND** returns `403` with code `reasoning_effort_not_allowed`
- **AND** the source receives no request

#### Scenario: Provider metadata cannot hide an enabled effort

- **GIVEN** a source-routed model and an API key with
  `allowedReasoningEfforts: ["low"]`
- **WHEN** a Responses request supplies
  `thinking: {"summary": "auto", "enabled": true}`
- **THEN** the service evaluates the enabled control as `medium`
- **AND** returns `403` with code `reasoning_effort_not_allowed`
- **AND** the source receives no request

#### Scenario: Effort-less provider control survives beside an allowed effort

- **GIVEN** a source-routed model and an API key with
  `allowedReasoningEfforts: ["low"]`
- **WHEN** a Responses request supplies `reasoning.effort: "low"` and
  `thinking: {"type": "adaptive", "budget_tokens": 2048}`
- **THEN** the source receives both the authorized canonical effort and the
  original `thinking` object

#### Scenario: Persistent policy

- **WHEN** a Codex client selects Persistent using a disabled wire effort, or requests the public persistent deadline
- **THEN** the Persistent selection is checked against the key before any dispatch
- **AND** a disallowed selection is rejected with the existing reasoning error
