## ADDED Requirements

### Requirement: Native Lite handoff recognizes completed Code Mode calls

Only the direct native Lite quota check MAY recognize a historical `functions.exec` custom call or `functions.wait` function call with a unique, matching portable declaration in the original tool bundle. Each call MUST be paired with its result before a completed answer. Local identity MUST retain the namespace until the existing wire serialization step.

#### Scenario: A completed tool result belongs to an earlier question

- **WHEN** Codex sends the full eligible transcript after a quota rejection on a later question
- **THEN** the replacement receives the completed call with the original input, call ID, output and subsequent answer
- **AND** the proxy does not issue a new invocation or change the declared tool bundle

#### Scenario: The namespace is unsupported or ambiguous

- **WHEN** a namespaced call is undeclared, has the wrong type, lacks a result, has conflicting declarations or refers to another namespace
- **THEN** it cannot authorize this handoff
- **AND** general replay and HTTP bridge classification remain unchanged

### Requirement: Completed native Lite transcripts retain assistant progress

Native Lite quota recovery MUST preserve historical assistant commentary and its phase in order when a subsequent completed answer closes the same exchange. Commentary MUST NOT count as a completed answer or permit an incomplete tool exchange to move between accounts.

#### Scenario: The assistant reported progress before a completed tool exchange

- **GIVEN** a full native Lite transcript containing a progress message, an ordered local tool call and result, a final answer and a new user message
- **WHEN** a verified quota handoff occurs over direct HTTP or WebSocket
- **THEN** the replacement receives the progress message, tool exchange and final answer in their original order with only response-owned bookkeeping removed

#### Scenario: The next user message precedes the answer

- **WHEN** a user message follows commentary without an intervening completed answer, even if a later exchange is complete
- **THEN** native Lite quota recovery MUST NOT authorize a replacement

### Requirement: An independent native HTTP resend can prove a WebSocket quota rejection

The proxy MUST recognize a verified native Lite quota reconnect on the direct HTTP path when a client supplies its entire unanchored request there. The same complete input, output, rejected delta, model, turn, thread, process session, API key and portability checks MUST apply. The original anchored delta MUST stay with its owner.

#### Scenario: Only the full reconnect exceeds the negotiated frame size

- **GIVEN** a complete WebSocket turn followed by a delta rejected for quota before acceptance
- **WHEN** the client reconnects and submits the exact full unanchored transcript over HTTP
- **THEN** selection excludes the rejected account and requests soft thread reallocation
- **AND** the replacement receives the full portable history without old response item IDs or reasoning bookkeeping
- **AND** the proxy retires the matching local anchor at replacement dispatch without invalidating explicit owner lookups

#### Scenario: The HTTP body cannot prove the rejected turn

- **WHEN** the HTTP request has an explicit anchor or turn state, a mismatched identity, changed history, an unsupported control, a file reference or a WebSocket-only envelope
- **THEN** the WebSocket rejection cannot authorize any change to the HTTP request or its account selection

#### Scenario: Reconnect recovery is disabled

- **WHEN** deterministic failover is disabled, single-account mode is active or the request uses the SDK contract
- **THEN** this cross-transport recovery is unavailable

### Requirement: Native Lite HTTP resends retain the transferred prefix

After a verified native Lite quota handoff over HTTP or WebSocket, a direct native HTTP request dispatched to that replacement account MUST repeat the removal of response-owned bookkeeping from the exact original prefix when the full unanchored request remains portable and bounded local evidence matches. The proxy MUST preserve the newer suffix, retry budget and ownership restrictions and MUST retain only numeric metadata and digests in this cache.

#### Scenario: An interrupted replacement is retried

- **WHEN** the native client repeats the same full HTTP input after an interrupted replacement response with matching key, model, thread and session on the replacement account
- **THEN** the upstream receives the same portable input as on the handoff
- **AND** an echoed turn token remains the primary affinity key

#### Scenario: A bypassed HTTP bridge issued a token before handoff

- **WHEN** a full retry echoes the exact proxy-issued HTTP token and the same turn and input after direct dispatch, without a resolved owner
- **THEN** the proxy MAY seed a new turn mapping from the thread preference
- **AND** an existing owner, an unrecognized token, changed input or a mismatched turn cannot be overridden

#### Scenario: A later turn adds output and new input

- **WHEN** a complete native HTTP request extends the verified client prefix after an HTTP or WebSocket handoff
- **THEN** only the original prefix loses old item IDs and reasoning
- **AND** all new items, their IDs, reasoning, tool pairs and images remain intact

#### Scenario: A larger turn switches transports after a WebSocket replacement

- **WHEN** an eligible replacement takes over a verified WebSocket quota reconnect using soft thread locality
- **THEN** selection MUST request reallocation of the exhausted thread preference for subsequent HTTP turns
- **AND** the process default, other threads and any hard owner remain independent

#### Scenario: The later HTTP turn is interrupted

- **WHEN** that same account receives a matching extended input under a new proxy-issued HTTP token and the native client retries the exact turn
- **THEN** both dispatches retain the new suffix and apply only the original prefix projection
- **AND** the token cannot establish a match for a changed suffix or extend the evidence lifetime

#### Scenario: A second handoff occurs

- **WHEN** a later request proves a new quota handoff to another eligible account
- **THEN** the new transfer uses the full original client view including the newer items
- **AND** a subsequent matching retry on that account repeats that transfer's projection

#### Scenario: Evidence does not apply

- **WHEN** a prefix changes, request identities disagree, the selected account or key differs, or evidence has expired, been evicted or is absent
- **THEN** the prior handoff cannot change the request

#### Scenario: The request is outside the verified contract

- **WHEN** a request is anchored, carries provider turn state, a file reference or opaque history, uses the SDK contract, or fails full Lite validation
- **THEN** the prior handoff cannot alter the request or authorize any replay
