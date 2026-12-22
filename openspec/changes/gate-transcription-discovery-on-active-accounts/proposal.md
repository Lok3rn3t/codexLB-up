## Why

Speech clients can discover `gpt-4o-transcribe` even when their key has no active subscription account to serve it.

## What Changes

- Require an active Codex OAuth account within the caller's account scope for OpenAI-compatible list and lookup of `gpt-4o-transcribe`.
- Use stored account state for discovery and preserve the existing transcription request path.
- Keep a visible entry when the key explicitly selects an enabled audio source that serves the same ID independently of OAuth.

## Capabilities

### Modified Capabilities

- `model-catalog-compat` applies account visibility to subscription transcription discovery.

## Impact

The change affects OpenAI-compatible model discovery and requires no configuration or database migration.
