## MODIFIED Requirements

### Requirement: Native Codex preserves upstream failure lifecycle

For external native Codex subscription HTTP/SSE Responses, the proxy MUST
finish a writable HTTP body on a recognized transport failure or missing
Responses terminal. It MUST NOT synthesize a terminal event or `[DONE]`,
expose internal markers or start another generation at the delivery boundary.
It MUST preserve actual terminal events, cancellation, unrelated exceptions,
settlement, accounting, resource cleanup and internal owner handoff.

#### Scenario: An ambiguous transport failure precedes the first event

- **WHEN** the startup probe encounters a transport interruption, a marked synthetic failure, empty EOF or a lone `[DONE]`
- **THEN** the HTTP body finishes without a Responses terminal or a new HTTP rejection
- **AND** the proxy closes the service stream without replaying the request

#### Scenario: A startup rejection keeps its HTTP status

- **WHEN** the native startup probe receives an HTTP 429 rejection with a safe retry hint
- **THEN** the proxy returns the public JSON error with HTTP 429 and the retry hint

#### Scenario: Native Codex sees a truncated SSE lifecycle

- **GIVEN** a native Codex HTTP request has received a non-terminal SSE event
- **WHEN** upstream closes without a terminal event
- **THEN** downstream HTTP framing finishes without a synthetic terminal event or `[DONE]`
- **AND** proxy cleanup and failure accounting still complete

#### Scenario: A known error arrives after the startup probe hands off

- **GIVEN** the native response headers have already been sent
- **WHEN** a transport exception or a marked synthetic failure reaches the body
- **THEN** the client can read to HTTP EOF while the Responses terminal stays missing
- **AND** no new generation is attached to that response

#### Scenario: An upstream terminal has the same code as a transport failure

- **WHEN** upstream sends a genuine `response.failed` event with `upstream_unavailable`
- **THEN** the client receives the failure event with the upstream error

#### Scenario: Non-native client keeps the terminal umbrella

- **GIVEN** an OpenAI SDK or other non-native client receives the same upstream
  truncation
- **WHEN** codex-lb normalizes the stream
- **THEN** the client receives the existing terminal `response.failed` shape
