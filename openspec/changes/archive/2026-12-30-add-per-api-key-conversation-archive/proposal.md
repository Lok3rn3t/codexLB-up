## Why

Operators investigating unexpected usage on one downstream API key need full upstream conversation payloads for that key. The global archive switch collects every supported conversation, exposing unrelated traffic and making targeted diagnosis more difficult.

## What Changes

- Add an opt-in conversation archive checkbox to API key creation and editing.
- Apply the key policy to authenticated Codex Responses and compact traffic, including both WebSocket paths, using the existing recorder and retention policy.
- Include the internal API key identifier in attributed archive records and audit explicit per-key recording changes.

## Capabilities

### New Capabilities

None.

### Modified Capabilities

- `api-keys`: Persist and expose the per-key recording policy.
- `proxy-runtime-observability`: Resolve selective recording using verified request attribution.

## Impact

- API key database migration, dashboard API and dialogs, upstream archive gate and request attribution.
- Existing keys default off. The global recording policy and archive retention remain applicable. No new environment variable or archive format is required.
