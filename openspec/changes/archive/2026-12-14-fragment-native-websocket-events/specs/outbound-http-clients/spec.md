## ADDED Requirements

### Requirement: Native WebSocket messages cross IPC within the line limit

The native adapter MUST require `websocket_ipc_fragments_v1` before dispatch and enable it per connection. The worker MUST split opaque events into bounded UTF-8 or binary fragments only for clients opting in. The adapter MUST preserve order, validate cumulative raw bytes against the configured limit, expose only complete messages and return one receive credit per delivered message. Send acknowledgements, shutdown and sibling exchanges MUST remain independent of reassembly.

#### Scenario: A valid message expands during encoding
- **WHEN** a permitted text message exceeds 24 MiB after JSON escaping
- **THEN** each IPC line fits the reader and the client receives exactly the original message once
- **AND** the next message and other sockets continue normally

#### Scenario: A fragment sequence cannot complete
- **WHEN** a fragment changes kind, exceeds the byte limit, or a socket terminates before its final fragment
- **THEN** the adapter never delivers a partial message or an extra receive credit
- **AND** termination and local cancellation release the partial buffer

#### Scenario: Only the worker has been upgraded
- **WHEN** an older client does not request fragments
- **THEN** the worker keeps its original event shape and never sends a partial message
