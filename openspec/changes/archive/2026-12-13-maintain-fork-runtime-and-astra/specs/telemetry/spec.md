## REMOVED Requirements

### Requirement: Telemetry payload field allowlist
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Consent state and default activation
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: One-time consent dialog with exact payload preview
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Settings toggle and environment kill switch
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Startup notice while undecided
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Disabled means zero telemetry traffic
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Client family allowlist mapping
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Model catalog allowlist with per-model reasoning mix
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Fail-honest request-family attribution
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Random instance identity
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Transmission cadence and failure isolation
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Bucketed sensitive aggregates
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Snapshot payload declares active consent
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Dashboard opt-out notification
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

### Requirement: Recognized Pro-family plans share the coarse Pro bucket
**Reason**: This distribution disables the upstream telemetry feature.
**Migration**: Existing database columns remain intact. No operator action is required.

## ADDED Requirements

### Requirement: Fork builds never transmit anonymous usage data

The application MUST NOT schedule anonymous telemetry, send registration, activation, snapshot or opt-out traffic, build a preview, or create an identity in response to a settings request. This MUST hold regardless of legacy dashboard consent and environment values. Local request logging, metering and explicitly configured observability MUST remain independent.

#### Scenario: Upgrade from an enabled installation

- **GIVEN** a saved enabled decision and an enabled environment override
- **WHEN** the application starts, serves requests and shuts down
- **THEN** no telemetry task or collector connection is created

#### Scenario: An older client changes consent

- **WHEN** a dashboard client reads or updates the telemetry setting, including a preview request
- **THEN** the authenticated compatibility endpoint reports disabled, inactive and no preview
- **AND** no consent or identity is written and no opt-out is sent

#### Scenario: Dashboard opens

- **WHEN** the operator visits the dashboard and settings
- **THEN** no consent prompt, telemetry control or telemetry API request appears
