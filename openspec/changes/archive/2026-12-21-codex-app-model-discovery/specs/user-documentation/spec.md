## MODIFIED Requirements

### Requirement: Client examples isolate proxy credentials

The published Codex, OpenCode, OpenClaw, Hermes and Python SDK examples MUST use
the documented Responses transport. Examples for a protected proxy SHALL read
the proxy API key from `CODEX_LB_API_KEY`. The signed-in Codex example MUST
identify the proxy as trusted and explain that it can receive the user's
OpenAI credential.

#### Scenario: Setting up an ordinary Codex provider

- **WHEN** a user follows the quick start or downloads the Codex example
- **THEN** both select `gpt-6-astra` with `xhigh` effort and the `codex-lb` provider named `openai`
- **AND** the signed-in example enables `requires_openai_auth`, WebSockets, standalone web search and `features.api_key_model_discovery`
- **AND** the provider's `model_catalog_url` appends `/models` to the loopback Codex `base_url`
- **AND** the ordinary provider has no required-capability header
- **AND** the separate named profile continues to require its own proxy key

#### Scenario: Connecting to a protected Codex proxy

- **WHEN** a user follows the proxy API key instructions
- **THEN** the provider uses `env_key = "CODEX_LB_API_KEY"` with `requires_openai_auth = false`
- **AND** model discovery uses the same trusted origin as the Responses endpoint

#### Scenario: Using the compatible API

- **WHEN** a user selects a model from the OpenCode, OpenClaw, Hermes or Python SDK guide
- **THEN** the configured provider targets the v1 Responses endpoint
- **AND** the documented default context budget, when specified, matches the bundled catalog
