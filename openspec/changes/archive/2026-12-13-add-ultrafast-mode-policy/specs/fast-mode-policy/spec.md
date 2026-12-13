## ADDED Requirements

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
