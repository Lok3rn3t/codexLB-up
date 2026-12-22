## Why

OpenAI-compatible speech clients can use the built-in subscription transcription route by ID, but clients that validate the configured ID against `GET /v1/models` report it missing.

## What Changes

- Advertise `gpt-4o-transcribe` as an audio transcription model in the OpenAI-compatible catalog where the key permits it.
- Return the same entry from model lookup. Preserve subscription transcription routing and the Codex-native catalog.

## Non-goals

- Add a subscription route for `gpt-transcribe` or change the backend model selection.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `model-catalog-compat` adds discovery for the built-in transcription model.

## Impact

The change affects OpenAI-compatible model listing and lookup. It requires no settings or migrations.
