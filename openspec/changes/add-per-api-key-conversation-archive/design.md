## Context

The archive writer records upstream transport frames through one synchronous gate. HTTP streams, native downstream WebSockets, and HTTP bridge WebSockets already carry validated API key data or a request state at the upstream send/receive boundary.

## Decisions

- Persist a non-null boolean on `api_keys` with a false default. A key opt-in augments the global switch. When global recording is enabled, all supported traffic still records.
- Bind the verified key policy to the actual request or attributed frame. Do not retain it on an upstream connection, because connections and reader tasks outlive individual turns. Unattributed transport frames use global recording only.
- Use the existing retention, redaction, request lookup and storage. Include the internal key ID in attributed records to support offline filtering without storing a bearer credential.
- Use the existing key policy refresh for new WebSocket turns and authenticated HTTP requests. An in-flight turn retains the policy snapshot with which it was accepted.

## Risks / Trade-offs

- Payloads include sensitive conversation content. The UI describes this before enabling and the API audits explicit recording changes.
- Unmatched transport frames cannot safely be attributed to a key. The selective path omits them.
