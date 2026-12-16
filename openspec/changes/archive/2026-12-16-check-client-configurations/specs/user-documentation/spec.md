## ADDED Requirements

### Requirement: Client examples isolate proxy credentials

The published Codex, OpenCode, OpenClaw, Hermes and Python SDK examples MUST use
the documented Responses transport. Examples for a protected proxy SHALL read
the proxy API key from `CODEX_LB_API_KEY`. The Codex examples MUST NOT opt into
forwarding credentials from OpenAI sign-in.

#### Scenario: Setting up an ordinary Codex provider

- **WHEN** a user follows the quick start or downloads the Codex example
- **THEN** both select the same ordinary model, provider and effort
- **AND** the ordinary provider has no required-capability header
- **AND** the separate named profile continues to require its own proxy key

#### Scenario: Using the compatible API

- **WHEN** a user selects a model from the OpenCode, OpenClaw, Hermes or Python SDK guide
- **THEN** the configured provider targets the v1 Responses endpoint
- **AND** the documented default context budget, when specified, matches the bundled catalog
