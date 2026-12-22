# Accept a verified native Lite reconnect after an early WebSocket quota rejection

## Why

Codex 0.179.0 can use a completed empty prewarm as the anchor for its first
full request. After an account rejects a later delta, the client reconnects
with the entire transcript. Reattaching the last response ID to this resend
sends it back to the exhausted owner and consumes the client retry budget.

## What Changes

Recognize the client's independent full resend after a confirmed quota or
rate rejection. Keep the original delta owner-bound. Check the exact prior
input, terminal output and rejected follow-up before omitting proxy anchor
injection. Keep only transient proof in the existing socket and thread state.

## Capabilities

### Modified Capabilities

- `responses-api-compat` covers native Lite reconnects on direct WebSockets.

## Impact

No new settings, durable context, retry loops or changes to SDK behavior.
The same restrictions on owner-bound data and trusted routing still apply.
