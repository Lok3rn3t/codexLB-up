## ADDED Requirements

### Requirement: OpenAI-compatible catalog advertises built-in audio transcription

The OpenAI-compatible `GET /v1/models` list and `GET /v1/models/{model_id}` lookup SHALL expose the built-in subscription transcription model `gpt-4o-transcribe` when the request's model visibility policy permits the ID. If an existing visible catalog entry has that ID, the system SHALL retain it and MUST list the ID only once. The built-in entry SHALL advertise `api_types: ["audio_transcriptions"]`.

The built-in entry MUST be available independently of Codex model-registry refresh. The service MUST NOT add it to the Codex-native catalog or advertise `gpt-transcribe` as a built-in model.

#### Scenario: An audio client discovers the subscription model

- **GIVEN** the Codex registry and Model Sources have no visible entry for `gpt-4o-transcribe`
- **WHEN** a caller permitted to see the model requests `GET /v1/models` or `GET /v1/models/`
- **THEN** the OpenAI-compatible list includes one audio transcription entry for `gpt-4o-transcribe`
- **AND** `GET /v1/models/gpt-4o-transcribe` returns the same entry

#### Scenario: A key excludes the model

- **WHEN** the key's allowlist or enforced model excludes `gpt-4o-transcribe`
- **THEN** the list omits the model and its lookup returns `404 model_not_found`

#### Scenario: The ID is already present

- **WHEN** a visible registry or Model Source entry already has the ID `gpt-4o-transcribe`
- **THEN** OpenAI-compatible discovery returns that entry exactly once

#### Scenario: Native Codex and newer model discovery

- **GIVEN** no upstream or Model Source entry for either transcription model
- **WHEN** a client requests the Codex-native catalog
- **THEN** it omits both transcription model IDs
- **AND** the OpenAI-compatible catalog omits `gpt-transcribe`

## MODIFIED Requirements

### Requirement: Bootstrap model catalog is available before refresh

Before the first successful upstream model-registry refresh, the system MUST
serve a conservative static catalog of known Codex model slugs from both
`GET /v1/models` and `GET /backend-api/codex/models`. This static catalog is a
bundled fallback for startup/offline paths; refreshed upstream model-registry
data remains the authoritative source once available. A replica that starts
while a fresh persisted registry snapshot exists SHALL serve the persisted
catalog (not the bootstrap catalog) before its first scheduler tick; the
bootstrap catalog remains the floor only when no persisted or refreshed
snapshot is available. The bootstrap catalog MUST
include `gpt-5.6-sol`, `gpt-5.6-terra`, `gpt-5.6-luna`, `gpt-5.5`,
`gpt-5.4`, `gpt-5.4-mini`, `gpt-5.3-codex`, `gpt-5.3-codex-spark`,
`gpt-5.2`, and `codex-auto-review`, and MUST NOT invent unverified variant
slugs such as `gpt-5.5-pro` or a bare `gpt-5.6`. `gpt-5.3-codex` and
`gpt-5.3-codex-spark` were dropped from upstream's bundled catalog at
codex rust-v0.144.x but remain retained for older pinned clients because the
upstream backend still serves them.

#### Scenario: OpenAI-compatible models endpoint serves bootstrap slugs

- **GIVEN** the model registry has no refreshed upstream snapshot
- **AND** no persisted registry snapshot is available
- **WHEN** a client calls `GET /v1/models`
- **THEN** the Codex generation entries contain exactly the bootstrap model slugs
- **AND** the response includes `gpt-5.6-sol`, `gpt-5.6-terra`, and `gpt-5.6-luna`
- **AND** the response does not include `gpt-5.5-pro` or bare `gpt-5.6`

#### Scenario: Codex-native models endpoint serves GPT-5.6 bootstrap metadata

- **GIVEN** the model registry has no refreshed upstream snapshot
- **WHEN** a client calls `GET /backend-api/codex/models`
- **THEN** the `gpt-5.6-sol`, `gpt-5.6-terra`, and `gpt-5.6-luna` entries include representative upstream metadata including context-window, visibility, speed-tier, and reasoning fields
- **AND** Sol and Terra advertise `low`, `medium`, `high`, `xhigh`, `max`, and `ultra`
- **AND** Luna advertises `low`, `medium`, `high`, `xhigh`, and `max`

#### Scenario: Replica startup with a fresh persisted snapshot serves the persisted catalog

- **GIVEN** a fresh persisted registry snapshot exists whose catalog differs from the bootstrap catalog
- **WHEN** a replica starts and a client calls `GET /v1/models` before the first refresh tick
- **THEN** the response reflects the persisted catalog, not the bootstrap catalog
