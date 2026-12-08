## Decisions

Recognize close code `1009` at the HTTP bridge and direct-relay transport-end
boundaries before selecting a replay. Share the close-code predicate and the
error message across both paths. Keep reservations, gates, stream leases, and
error delivery in the existing terminal finalizer.

For example, when the only selected account rejects a request with close code
`1009`, the caller receives `payload_too_large`. A later smaller request can
select that same account. HTTP responses that have already started deliver the
terminal error through SSE.

The direct relay may carry an authorization error from a security-work retry.
A size rejection from the replacement connection supersedes that earlier
attempt's fallback. Other explicit request-state overrides retain their existing
precedence.

## Evidence and limits

The predicate uses the close code exposed by the WebSocket adapter. Some
adapters expose a locally sent `1009` after a receive-limit overflow. The error
message therefore describes a WebSocket message-size limit without asserting a
particular server-side cap. Arbitrary exception text supplies no size evidence.

Regression tests cover both close and error adapter messages, HTTP and SSE
commitment, direct WebSocket output, stale retry errors, account reuse, and
resource settlement.
