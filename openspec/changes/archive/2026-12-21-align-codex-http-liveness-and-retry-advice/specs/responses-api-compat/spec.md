## ADDED Requirements

### Requirement: Direct native Codex HTTP streams keep the parsed event timer alive

External native Codex subscription streams outside the HTTP bridge MUST emit
`codex.keepalive` only after an idle interval on a committed body. The proxy
MUST honor the request's effective `sse_keepalive_interval_seconds` and
suppress generated frames when it is zero. It MUST preserve upstream
deadlines, terminal events, cancellation, cleanup and failure handling.

#### Scenario: A direct request waits for its first event

- **GIVEN** the native HTTP response has started without a first event
- **WHEN** the configured idle interval elapses
- **THEN** a JSON `codex.keepalive` event reaches the client
- **AND** no synthetic response ID, output, usage or completion is created

#### Scenario: A direct request pauses between events

- **WHEN** the upstream pauses after `response.created`
- **THEN** the client receives liveness events during the gap
- **AND** an upstream terminal stops further generated liveness events

#### Scenario: The upstream sends comments more often than the idle interval

- **WHEN** comment-only SSE frames arrive during an otherwise quiet native stream
- **THEN** the proxy relays the comments without postponing the next data heartbeat

#### Scenario: Smart admission chooses the bridge but delivery falls back to direct HTTP

- **GIVEN** the routing policy admits a request to the bridge
- **WHEN** the service bypasses it for a large request or switches to direct delivery after a safe pre-submit failure
- **THEN** the direct timer applies after the probe even if the final transport choice came after HTTP commitment
- **AND** no direct heartbeat is sent while the bridge owns delivery

#### Scenario: Existing delivery policies retain control

- **WHEN** the startup probe is active or the stream uses the HTTP bridge, an internal forward, an explicit SDK marker or a model source
- **THEN** the direct native timer adds no frames to that path

#### Scenario: A client leaves during an idle gap

- **WHEN** the consumer disconnects during a pending read
- **THEN** the outstanding read is drained and the upstream iterator is closed

### Requirement: Native Codex reads retry advice after HTTP commitment

For a native Codex stream, a proxy-generated `response.failed` with valid
retry advice MUST expose it as `response.error.headers["Retry-After"]`.
It MUST preserve the existing SSE retry field and the startup HTTP status
and header behavior. The proxy MUST NOT copy arbitrary headers, alter SDK
events or create a terminal for an ambiguous transport failure.

#### Scenario: A cooldown blocks a committed continuation

- **WHEN** the proxy refuses a committed native request with a 12 second cooldown
- **THEN** the failure event contains `Retry-After` set to `12` and the SSE retry field remains `12000`

#### Scenario: Retry advice is validated

- **WHEN** an error carries an invalid retry header, including a line break or non-ASCII digits
- **THEN** a valid delay in seconds is used if available
- **AND** otherwise the generated error omits the headers field

#### Scenario: Genuine upstream retry advice survives

- **WHEN** an upstream failure already contains its own retry metadata
- **THEN** the native stream preserves the upstream event without replacing that advice
