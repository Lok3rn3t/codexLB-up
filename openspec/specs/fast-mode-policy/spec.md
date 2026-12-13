# Fast Mode Policy Specification

## Purpose

Define how operators can independently prevent outbound requests from
selecting the priority and Ultrafast service tiers.

## Requirements

### Requirement: Operators can prohibit priority service tiers

The dashboard settings API MUST persist and return a boolean
`prohibitFastMode` setting. It MUST default to `false`. When enabled, the
service MUST prevent every outbound Responses request whose `service_tier`
canonicalizes to `priority`, regardless of whether the tier came from a model
alias, explicit client input, an API-key enforced tier, a default, or an
owner-forwarded payload. The administrator prohibition MUST take precedence
over API-key service-tier enforcement. A prohibited tier MUST be represented
on the upstream wire by omitting `service_tier`; absent and non-priority values
MUST retain their existing behavior. The setting MUST take effect before
model-source selection, quota reservation, request-state capture, request
logging, serialization, and upstream OpenAI forwarding for HTTP requests; a
Codex WebSocket connection MUST use the policy resolved when that connection
began. Each stripped tier MUST emit an info-level diagnostic containing the
request ID and stripped value.

#### Scenario: Operator disables Fast Mode for a harness alias

- **GIVEN** `prohibitFastMode` is enabled
- **WHEN** a Codex harness request uses `model: "gpt-5.6-sol-xhigh-fast"`
- **THEN** the upstream request uses `model: "gpt-5.6-sol"`
- **AND** the upstream request uses `reasoning.effort: "high"`
- **AND** the upstream request omits `service_tier`

#### Scenario: Operator disables an explicit priority tier

- **GIVEN** `prohibitFastMode` is enabled
- **WHEN** a client sends `service_tier: "priority"` or its canonical `"fast"` alias
- **THEN** routing, quota reservation, request logging, and the upstream payload observe no requested service tier
- **AND** the upstream request omits `service_tier`

#### Scenario: Global prohibition overrides API-key enforcement

- **GIVEN** `prohibitFastMode` is enabled
- **AND** an API key enforces `service_tier: "priority"`
- **WHEN** a request is prepared with that API key
- **THEN** API-key enforcement provenance remains available to its callers
- **AND** the effective upstream request omits `service_tier`

#### Scenario: Non-priority wire behavior is unchanged

- **GIVEN** `prohibitFastMode` is enabled
- **WHEN** a request has no `service_tier` or has a tier that does not canonicalize to `priority`
- **THEN** the policy does not change that field

#### Scenario: Fast Mode prohibition is disabled by default

- **GIVEN** the operator has not changed the setting
- **WHEN** a request explicitly selects priority or a supported qualified model alias contains the `fast` token
- **THEN** the request continues to use `service_tier: "priority"`

#### Scenario: Dashboard warmup obeys Fast Mode prohibition

- **GIVEN** `prohibitFastMode` is enabled
- **AND** the configured warmup model or API-key enforced model is a qualified Fast Mode alias
- **WHEN** the dashboard submits a warmup request
- **THEN** the upstream warmup request preserves the canonical model and reasoning effort
- **AND** the upstream warmup request omits `service_tier`

#### Scenario: WebSocket explicit priority obeys the connection policy

- **GIVEN** a Codex WebSocket connection began while `prohibitFastMode` was enabled
- **WHEN** a `response.create` frame carries `service_tier: "priority"`
- **THEN** its upstream payload omits `service_tier`
- **AND** its effective request state omits `service_tier`

#### Scenario: Policy changes are audited

- **WHEN** an operator changes `prohibitFastMode`
- **THEN** the `settings_changed` audit entry includes `prohibit_fast_mode` in `changed_fields`

### Requirement: Operators can prohibit Ultrafast independently of Fast

The dashboard MUST provide independent Prohibit Fast Mode and Prohibit
Ultrafast switches in Routing. The settings API MUST persist and return
`prohibitUltrafastMode` as a boolean defaulting to false on new and upgraded
installations. Omitted fields MUST preserve the current settings.

#### Scenario: An operator changes the Ultrafast setting

- **WHEN** an operator changes `prohibitUltrafastMode`
- **THEN** the settings audit event records `prohibit_ultrafast_mode` as changed
- **AND** the existing Fast setting remains unchanged

### Requirement: The proxy applies both speed controls before dispatch

When enabled, `prohibitUltrafastMode` MUST remove the `ultrafast` service tier
after API-key enforcement and before routing, reservation, request logging and
serialization. It MUST cover Responses, compact, Chat Completions, model-source
and forwarded requests. A direct WebSocket MUST use the settings from the start
of that connection. Neither control SHALL change model, reasoning effort or
upstream-reported tiers.

#### Scenario: Only Ultrafast is prohibited

- **WHEN** only `prohibitUltrafastMode` is enabled
- **THEN** explicit and API-key-enforced Ultrafast requests omit `service_tier`
- **AND** Fast requests still use `priority`

#### Scenario: Only Fast is prohibited

- **WHEN** only `prohibitFastMode` is enabled
- **THEN** priority requests omit the tier and supported Ultrafast requests retain `ultrafast`

#### Scenario: Both switches are enabled

- **WHEN** both switches are enabled
- **THEN** the proxy removes `fast`, `priority` and `ultrafast` without changing other tiers

### Requirement: Inspect the provider response separately from the requested service tier

When a request specifies a service tier, the dashboard SHALL display an actual tier only from the upstream-reported value. A missing returned tier SHALL be visibly unconfirmed. Rows with neither requested nor actual tiers MAY retain a historical service label. Request details SHALL expose queue, first upstream event, response creation and first token times independently and preserve missing and zero measurements.

#### Scenario: Fast request receives default
- **WHEN** the requested tier is priority and the returned tier is default
- **THEN** the row shows default with a separate priority request label and matches the different-tier filter

#### Scenario: No confirmation
- **WHEN** the request specifies a tier but the provider omits it
- **THEN** the row shows the requested value as unconfirmed even when the local service tier equals the requested value

### Requirement: Filter complete request history by service tier confirmation

The list and filter options endpoints MUST accept an optional tierStatus of matched, different or unconfirmed. Each selection MUST require a nonblank requested tier and apply before pagination and aggregation. Comparison MUST ignore surrounding spaces and case and treat fast as priority. The dashboard MUST preserve the filter in the URL and clear it on reset.

#### Scenario: Unconfirmed results span multiple pages
- **WHEN** two visible requests lack confirmation and the client asks for a one-row page
- **THEN** the total is two, options reflect the filtered rows and a later unfiltered request has its own count

#### Scenario: No service tier was requested
- **WHEN** only a returned or legacy tier is recorded
- **THEN** the row appears without a tier filter and matches none of the explicit confirmation states
