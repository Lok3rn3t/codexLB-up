## Context

Codex 0.179.0 sends a developer `additional_tools` item followed by several
developer messages in a normal Lite conversation. The client can also send
`reasoning.context = "all_turns"` and UUIDs in client metadata. These
declarations and correlation fields do not require a prior response handle.
A client retry can supply the same transcript again, but it costs a second
HTTP request and can exhaust a short retry budget.

## Decisions

- Restrict this extension to the existing deterministic direct HTTP path
  for a native client with an unanchored full transcript rejected for
  rate limit or quota before visible output. Keep the file, turn-state,
  pinned owner and single-account checks.
- Validate the leading Lite bundle using the loadable function and custom
  tool rules, including one level of namespaces. Accept only contiguous
  initial developer text. Preserve instructions and declarations in their
  original order. A declaration never authorizes executing a tool.
- Verify the native originator, UUID correlation values and exact Lite
  reasoning context. Apply the ordinary checks to the remaining controls
  and retained conversation. Keep only validated complete direct call
  pairs. Apply the existing projection to remove response item identifiers
  and historical reasoning bookkeeping. A retained answer and new user
  input still have to follow.
- Leave durable prefix proofs, compaction, WebSocket delta requests,
  visible responses, SDK traffic and disabled failover unchanged.

## Risks and rollback

A new client shape can be nonportable. Unknown fields and opaque references
keep the original rejection path. The existing deterministic failover switch
can disable the handoff. No durable state conversion is required.
