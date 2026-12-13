## ADDED Requirements

### Requirement: Distinguish observed reasoning modes in the dashboard

The key editor MUST offer Persistent. Automation controls MUST accept Persistent on a supporting model. Request history MUST distinguish an observed Ultra or Persistent mode from the fixed effort and service tier. The dashboard MUST NOT infer Ultra from a fixed xhigh or max value alone.

#### Scenario: Review a Codex request

- **WHEN** an Astra Ultra request has an xhigh wire effort and priority speed
- **THEN** the operator can distinguish the mode, effort and speed

#### Scenario: Earlier rows

- **WHEN** the operator views older records with no mode evidence
- **THEN** the records retain their recorded effort without a guessed mode
