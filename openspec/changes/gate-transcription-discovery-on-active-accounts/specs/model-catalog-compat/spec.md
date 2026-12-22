## MODIFIED Requirements

### Requirement: OpenAI-compatible catalog advertises built-in audio transcription

OpenAI-compatible list and lookup MUST expose `gpt-4o-transcribe` only when key policy permits it and the caller can use an active Codex OAuth account. Discovery MUST use stored account state without an upstream probe. It MUST preserve an existing visible entry with that ID exactly once. The built-in entry MUST declare `api_types: ["audio_transcriptions"]` and stay out of Codex-native discovery. The proxy MUST NOT advertise `gpt-transcribe` as a built-in model.

#### Scenario: An audio client discovers the subscription model

- **GIVEN** the caller can use an active Codex OAuth account
- **AND** no visible registry or Model Source entry has the ID `gpt-4o-transcribe`
- **WHEN** a caller permitted to see the model requests `GET /v1/models` or `GET /v1/models/`
- **THEN** the OpenAI-compatible list includes one audio transcription entry for `gpt-4o-transcribe` independent of generation catalog refresh
- **AND** `GET /v1/models/gpt-4o-transcribe` returns the same entry

#### Scenario: A key excludes the model

- **WHEN** the key's allowlist or enforced model excludes `gpt-4o-transcribe`
- **THEN** the list omits the model and its lookup returns `404 model_not_found`

#### Scenario: The caller has no active Codex OAuth account

- **GIVEN** the key permits `gpt-4o-transcribe`
- **AND** the caller's account scope has no account in active status without a pending deletion
- **WHEN** the caller lists or retrieves models
- **THEN** the list omits `gpt-4o-transcribe` and its lookup returns `404 model_not_found`
- **AND** an account outside the key's assignment scope cannot make the model visible

#### Scenario: The ID is already present

- **GIVEN** a registry or Model Source entry has the ID `gpt-4o-transcribe`
- **WHEN** a caller lists or retrieves the model
- **THEN** OpenAI-compatible discovery preserves that entry exactly once when both model policy and account eligibility allow it
- **AND** it omits the ID when the caller has no active Codex OAuth account

#### Scenario: Native Codex and newer model discovery

- **GIVEN** no upstream or Model Source entry for either transcription model
- **WHEN** a client requests the Codex-native catalog
- **THEN** it omits both transcription model IDs
- **AND** the OpenAI-compatible catalog omits `gpt-transcribe`
