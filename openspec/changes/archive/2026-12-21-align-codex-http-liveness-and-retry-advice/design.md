## Context

On loopback, a Codex 0.179.0 profile with a 450 ms stream timeout timed out
during a 1.2 s quiet gap. Comment frames every 80 ms had the same outcome.
An ignored JSON event kept the turn alive. A proxy-generated failure with
only an SSE retry field triggered another attempt in about 0.2 s. A nested
two-second retry hint delayed the next attempt for the full interval.

## Decisions

- Start the idle timer only after the startup probe hands off the body.
  Send nothing immediately. Use the existing resolved interval. Exclude
  bridge-owned streams, internal forwards and model sources. The bridge
  has its own response-aware timing and capacity admission rules.
- Use the actual stream selected by the service. Initial bridge admission
  can precede a size or image bypass, or a permitted pre-submit fallback.
  A per-request signal makes that decision available at the HTTP writer
  without serializing the prompt a second time or changing replay rules.
- Emit a vendor event without generated output, response IDs or usage.
  Preserve upstream comments without counting them as parsed events.
  Stop after a terminal. Cancellation must drain any outstanding read
  before closing the service iterator. Never extend the upstream deadline.
- Share the validated startup retry value with generated native failures.
  Preserve the SSE retry field. Copy only the single public retry header.
  Do not modify actual upstream failure events or invent a retry budget.
- Verify direct HTTP and oversized WebSocket fallback using synthetic
  history in the installed client. Keep credentials, user conversation
  content and host addresses out of fixtures and documentation.

## Risks and rollback

A standalone HTTP heartbeat does not signal upstream progress. The existing
upstream and request deadlines remain authoritative. Operators can turn off
generated idle frames by setting the existing interval to zero. Reverting
the change restores the previous retry representation.
