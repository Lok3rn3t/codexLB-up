# telemetry Specification

## Purpose

Keep anonymous usage reporting disabled in this distribution, preserve the legacy settings API and isolate reporting from local accounting.

## Requirements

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
