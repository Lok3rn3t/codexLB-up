# Preserve HTTP framing when a Codex response stream fails

## Why

An interrupted native Responses stream currently escapes the body iterator
as an exception. The HTTP server may omit the last chunk, so Codex reports a
body decoder error instead of recognizing an incomplete Responses stream.
Screenshot-heavy turns can take this path even with WebSockets enabled.

## What Changes

- Finish the external native HTTP body on known transport failures, including
  an ambiguous failure before the first event. Leave the Responses lifecycle
  incomplete so Codex can handle recovery.
- Preserve existing startup rejection statuses, retry hints, internal owner
  acknowledgements, SDK error handling and genuine upstream terminals.
- Close the service stream and preserve cleanup and settlement ownership.
  Add no proxy replay or retry configuration.

## Capabilities

### Modified Capabilities

- `responses-api-compat` governs native HTTP stream failure handling.

## Impact

The external subscription-backed Codex Responses route, its regression tests
and operator guidance change. No migration or client extension is needed.
