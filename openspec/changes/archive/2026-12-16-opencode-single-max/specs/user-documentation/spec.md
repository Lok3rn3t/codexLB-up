## MODIFIED Requirements

### Requirement: Client configuration examples

Client examples SHALL reference published model IDs. The OpenCode example
MUST isolate the proxy from the built-in OpenAI provider, use an environment
variable for the key, and send Responses requests. Base model defaults and
variants SHALL use fixed efforts. The example MUST NOT send literal
`ultra` or `persistent` values as reasoning efforts.

#### Scenario: Choosing a model-specific effort

- **WHEN** a user selects a reasoning variant on a base model
- **THEN** available choices are the supported subset of `low`, `medium`, `high`, `xhigh` and `max`
- **AND** the selected variant keeps the detailed reasoning summary

#### Scenario: Selecting the Max alias

- **WHEN** a user looks for the former Max alias in the model picker
- **THEN** the example offers Max as a variant on the base model only

#### Scenario: Selecting Max on GPT-6.3 Astra

- **WHEN** a user selects `codexlb/gpt-6.3-astra#max` in OpenCode
- **THEN** the Responses request targets `gpt-6.3-astra` with fixed effort `max` and no service tier override

#### Scenario: Selecting the Persistent alias

- **WHEN** a user selects the dedicated GPT-6.3 Astra Persistent profile
- **THEN** the request targets `gpt-6.3-astra` with `reasoning.effort` set to `disabled` and no service tier override
- **AND** the guide explains that OpenCode does not provide the Codex continuation loop through this setting
