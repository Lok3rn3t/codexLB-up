## Why

After a quota handoff the native client still has the original history.
A trace of three turns showed that an HTTP retry and a later full request
included the first account's response IDs and reasoning items again. A
provider that treats these as account-owned can reject the conversation.

## What Changes

- Recognize a full HTTP resend that proves a quota rejection on the
  preceding WebSocket. Its serialized history can exceed the negotiated
  frame size even when the original delta fit.
- Bind a short-lived, local proof of a validated Lite handoff to its
  replacement account, API key scope, model, thread and process session.
- For direct HTTP retries and later full native requests, repeat the
  existing cleanup on the exact transferred prefix only. Leave subsequent
  items intact.
- Retain historical assistant progress in a completed Lite exchange. A
  progress update alone cannot establish that the assistant finished.
- Validate historical Code Mode calls against their local declarations.
  Keep namespaces in the local identity and apply normal wire serialization.
- Let an exact client retry seed its new HTTP turn mapping from thread
  affinity when the bypassed bridge issued that token. Keep existing
  owners, admission and replay decisions intact.

## Capabilities

### Modified Capabilities

- `responses-api-compat` covers full HTTP retries of quota-rejected Lite
  deltas and continuity after the handoff.

## Impact

The change affects direct Responses streaming and WebSocket quota
reconnects. It adds bounded in-memory evidence and no persistent storage,
new retry, setting, client change or schema migration.
