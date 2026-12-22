## Context

The client may alternate transports as history grows. When it retries an
interrupted HTTP response or submits a later turn it can recreate the
complete input from its own history, including IDs removed on handoff.

## Decisions

- An installed client asked a synthetic dynamic tool for one value through
  Code Mode. The next full Lite transcript contained a `functions.exec`
  custom call, a matching result and an answer. The ordinary classifier
  rejects any namespaced call, so the next question could not leave its
  exhausted owner. Accept only completed, paired Code Mode calls in the
  direct Lite validation view, after checking the exact name, type and
  unique declaration. Preserve namespace identity in the stored proof
  and local payload. Keep general replay and bridge checks unchanged.
- Native Codex can record assistant commentary before tool calls and
  the final answer. Its text and phase belong in the transcript. A later
  completed answer must close the exchange before the next user input.
  Tool calls must still have their original results in order. A partial
  answer or an outstanding call cannot establish a turn boundary.
- The client can reconnect a WebSocket, reject its own oversized full
  request locally and use HTTP. Reuse the same ordered history proof for
  that independent HTTP body. Require a native unanchored direct request,
  matching header and metadata identities, and every existing quota guard.
  HTTP carries neither a WebSocket envelope nor a frame timing field.
  Exclude the rejected owner and request soft thread reallocation. Retire
  only the matching local anchor when the replacement is dispatched.
  Explicit response IDs still use the existing owner lookup.
- Capture a fingerprint and item count from the original client input
  only when the existing native Lite quota projection succeeds. Bind the
  proof to the destination selected for the replacement dispatch.
- Use per-service bounded storage with monotonic expiry. Store digests
  and numeric metadata only. A different process has no such evidence.
- Check the matching thread and process session in both the headers and
  native metadata. Require the original API key scope, model, destination
  and exact prefix. Validate the complete request again before changing
  the dispatch copy. Keep the client view for any later quota decision.
- Preserve explicit response or conversation anchors, provider turn
  state, account files, SDK traffic or unsupported history. A synthesized
  turn token on the client's own HTTP retry remains the primary key.
- A three-account trace showed that a new HTTP token from a bypassed
  bridge could select an unrelated third account on the first retry.
  Check a digest of the locally issued token and original turn against
  the exact replay. Supply the existing thread preference only as an
  initial seed. Existing mappings take precedence, and selection can
  decline the preference. Never infer provenance from token syntax alone.
- Keep the latest issued turn digest for a matching replacement. It
  includes the new suffix so a retry after a later interruption must
  match both parts. Updating the digest does not renew the deadline.
- Reuse existing projection rules on the old prefix. Retain new IDs,
  reasoning and tools verbatim. This operation cannot grant replay
  authority, override a required account or create an extra attempt.
- Request reallocation of the existing soft thread preference when a
  verified WebSocket reconnect excludes its exhausted owner. Otherwise
  a later HTTP turn can select a third account because the previous
  fallback was request-local. Leave process and hard ownership untouched.

## Risks and rollback

Changed serialization, eviction, expiry or a different replica leaves
the previous behavior in place. Disabling the feature or restarting the
process discards eligibility without modifying any thread or database.
