## MODIFIED Requirements

### Requirement: Client configuration examples

Client examples SHALL reference published model IDs. The OpenCode example
MUST use the `openai` provider with the proxy's v1 base URL and
`CODEX_LB_API_KEY`. It SHALL leave the Responses transport to OpenCode.
The guide SHALL explain how to isolate the proxy from stored OpenAI
credentials. The example MUST NOT send literal
`ultra` or `persistent` values as reasoning efforts.

#### Scenario: Using a separate OpenCode configuration

- **WHEN** a reader already uses a direct OpenAI account
- **THEN** the guide provides a separate configuration and data directory for the proxy
- **AND** it explains that the built-in OpenAI catalog shares the configured endpoint

#### Scenario: Identifying proxy models in the picker

- **WHEN** a reader opens the OpenCode model picker
- **THEN** each model named in the example has a single ` LB` suffix
- **AND** the suffix does not change model IDs or variant IDs

#### Scenario: Choosing a fixed effort

- **WHEN** a reader starts a new chat with a base model
- **THEN** its configured default is a fixed effort supported by that model
- **AND** the example lists each supported fixed variant from `low`, `medium`, `high`, `xhigh` and `max` in that order
- **AND** each variant requests its matching effort and a detailed reasoning summary

#### Scenario: Selecting Max on GPT-6.3 Astra

- **WHEN** a user selects `openai/gpt-6.3-astra#max` in OpenCode
- **THEN** the request targets `gpt-6.3-astra` with effort `max` and no service tier override
- **AND** the picker has no separate Max alias

#### Scenario: Selecting Persistent on GPT-6.3 Astra

- **WHEN** a user selects the dedicated GPT-6.3 Astra Persistent profile and its `persistent` variant
- **THEN** the example maps it to `gpt-6.3-astra` with effort `disabled`, automatic reasoning summaries and encrypted reasoning content
- **AND** the guide identifies the OpenCode variant that activates session instructions and time reminders
- **AND** it distinguishes the active variant from the display of reasoning summaries
