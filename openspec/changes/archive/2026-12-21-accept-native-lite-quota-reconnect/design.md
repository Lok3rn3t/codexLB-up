## Context

A loopback test with the official client reproduced five unsuccessful
WebSocket reconnects before HTTP fallback. The client supplied all ten
items on each retry. Reusing the cached anchor reduced each request to
one item that required the first account.

## Decisions

- A client delta stays on its owner. Use only a later client-initiated
  request without a previous response ID on a fresh connection. Never
  auto-replay a rejected delta or claim the response ID is globally stale.
- Distinguish an empty, unanchored, zero-output no-generation prewarm on
  the same upstream socket from an arbitrary anchored turn. Retain a
  terminal output digest for this narrow case. Do not grant ordinary
  anchored replay coverage or create a prewarm ownership record.
- Bind quota evidence to the last completed response, socket, model, API
  key and thread, and check the rejected turn's correlation and input.
  Require the same complete input and terminal output, including their
  order. Extend a fixed-size digest across completed same-socket Lite
  turns. A client retry must restate every completed delta and output.
  The initial digest uses the existing request fingerprint. Additional
  ordered items extend it without retaining any message or image content.
  Keep the client view when a projected handoff itself completes.
  Clear rejection evidence on replacement completion or anchor retirement.
- Check the whole body using native Lite portability rules. Treat the
  WebSocket envelope and validated timing field as transport metadata.
  Keep the original controls. Omit response-owned bookkeeping and exclude
  the spent owner only for this verified new request.
- Preserve existing hard ownership, account selection and capability
  requirements. A disabled handoff or an unsupported transcript keeps
  ordinary continuity behavior.

## Risks and rollback

A future client may serialize outputs differently. Any mismatch leaves
the existing guarded path in effect. This extension uses the existing
deterministic failover switch and needs no migration.
