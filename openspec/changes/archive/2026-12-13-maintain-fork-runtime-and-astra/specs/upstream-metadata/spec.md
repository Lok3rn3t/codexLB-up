## ADDED Requirements

### Requirement: GPT-6.3 Astra offline discovery and pricing

The bundled public Codex catalog MUST include `gpt-6.3-astra` with release-matched metadata. Live discovery and account restrictions MUST retain precedence. Offline prices MUST support standard and Fast processing, cached reads and the long-context boundary without inferring an Ultrafast rate.

#### Scenario: Standard and Fast rates

- **WHEN** an Astra request uses at most 272000 input tokens
- **THEN** input, cached input and output cost USD 8, 0.40 and 40 per million tokens
- **AND** Fast costs twice those rates

#### Scenario: Long context

- **WHEN** total input exceeds 272000 tokens including cached tokens
- **THEN** the whole request uses rates of USD 16, 0.80 and 60 per million tokens
- **AND** Fast costs twice those rates

#### Scenario: Model access

- **WHEN** a client lists models before live discovery
- **THEN** an eligible client can select GPT-6.3 Astra with Fast and max reasoning
- **AND** the proxy preserves the public Codex context windows and modalities
