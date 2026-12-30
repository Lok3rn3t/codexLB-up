## ADDED Requirements

### Requirement: Verified Codex history survives a quota rejection on the HTTP session bridge

With deterministic failover enabled, the native bridge MUST allow one fresh dispatch on another eligible account after a proven pre-output quota rejection when the client resends complete portable history. The bridge MUST check the original scope, model, input prefix, prior completed output and current input before removing stale state. A stored owner, tool result, or client metadata alone MUST NOT authorize the transfer.

#### Scenario: Codex falls back to HTTP after WebSocket negotiation

- **GIVEN** account A completed a native turn with a supported local tool bundle and consecutive developer instructions
- **WHEN** Codex sends the full next turn through session-aware HTTP and A is out of quota
- **THEN** an eligible B receives the instructions, previous input and answer and the new question once without A's response ID
- **AND** the handoff works with recording disabled and requires no new persistent transcript

#### Scenario: Evidence expires or an explicit owner conflicts

- **GIVEN** a process retains at most 4,096 input and output proofs and 4,096 transfer records for at most one hour each
- **WHEN** the matching proof expires, is evicted, is missing from the current process or conflicts with the durable account, session or explicit response
- **THEN** that proof cannot remove an anchor or redirect a request
- **AND** the evidence stores digests, deadlines, counts and an internal recovery key without copying messages, tool arguments or file contents

#### Scenario: Retain local tool results

- **WHEN** verified history includes completed tool calls, results and a subsequent answer
- **THEN** the replacement receives each pair in order with the original call ID and result
- **AND** missing, duplicated, pending or mismatched results cannot authorize recovery

#### Scenario: The client sends the next full turn without a response ID

- **GIVEN** the replacement completed a transferred turn and the original thread still identifies its former owner
- **WHEN** the native client resends its original input and the verified answer in the same key, session, thread and model
- **THEN** route the next turn to the replacement using its isolated bridge session and the already transferred view of the history
- **AND** a different caller or a changed transcript cannot reuse that association

#### Scenario: Validate modern Codex metadata narrowly

- **WHEN** a complete native transcript contains supported local message metadata or a supported reasoning update in an all-turns conversation
- **THEN** the validator accepts a UUID turn ID, optional numeric creation time, lists of nonblank content kinds and typed provenance with optional boolean hook and string namespace
- **AND** unknown handles, files, opaque compaction, changed history and a partial assistant response still prevent a cross-account replay

#### Scenario: Preserve portable client updates

- **WHEN** the native client interleaves plain-text developer instructions, local tool exchanges and reasoning updates
- **THEN** preserve instruction order, supported reasoning controls, call IDs, results and empty annotations or log probabilities
- **AND** remove response item IDs and historical reasoning items only after verification
- **AND** reject foreign identifiers on the developer instructions, tool declarations or returned local tool results

#### Scenario: A local tool just finished when its owner ran out of quota

- **GIVEN** a terminal response contains only completed local calls, the bridge saw each call start and finish, and the stored manifest matches
- **WHEN** Codex returns the complete original input, the exact calls and one matching local result per call in order
- **THEN** the new account can consume the completed exchanges without executing a tool again
- **AND** an edited argument, orphan result, duplicate, reordered result, incomplete lifecycle or missing call prevents the transfer

### Requirement: Pinned Responses requests report verified pool exhaustion

A required owner MUST remain the only dispatch candidate for an owner-bound request. When that owner and the entire model- and key-eligible pool are demonstrably out of quota, the proxy MUST preserve a typed usage-limit failure on HTTP and WebSocket paths. It MUST return a known upstream reset time when available. Local capacity, stale windows, unknown owners and unexhausted alternatives MUST NOT count as proof.

#### Scenario: No eligible account has quota

- **GIVEN** each eligible account is exhausted until a known reset
- **WHEN** an anchored turn arrives or an eligible reconnect is attempted
- **THEN** HTTP returns 429 with both error code and type set to `usage_limit_reached` and the first usable pool reset in `resets_at`
- **AND** an equivalent WebSocket failure preserves the same quota information

#### Scenario: Both accounts reject the operation before output

- **GIVEN** neither A nor B has a usage snapshot proving a limit
- **WHEN** the owner reports a subscription limit and the single authorized replacement also reports a subscription limit
- **THEN** the bridge checks those observations against the current eligible pool before starting the HTTP stream
- **AND** for a pool of A and B it returns HTTP 429 with the earlier verified reset time
- **AND** a capacity error, authentication failure or untested eligible account cannot complete that proof

#### Scenario: Native retries collect only live refusals for the current turn

- **WHEN** direct HTTP fails over between eligible accounts or the native client reconnects with the verified full turn after a rejected WebSocket delta
- **THEN** combine live subscription refusals with unexpired usage windows for the same eligible pool
- **AND** return the first usable reset regardless of which account refused last, without retrying a proven exhausted pool
- **AND** preserve each account's own penalty and discard a prior refusal on a changed turn, expired reset or unverified resend

#### Scenario: Codex reuses an idle upstream socket after the whole pool reaches its limits

- **WHEN** a native WebSocket or session-aware HTTP continuation would reuse its completed owner's socket and every eligible account has a current exhausted usage window
- **THEN** reject before the next upstream send, release any request reservation and leave the completed anchor intact
- **AND** use a status-bearing 429 WebSocket error for the native client before creation so it does not retry a broken stream

#### Scenario: Only the owner is exhausted

- **WHEN** a different eligible account has capacity
- **THEN** the proxy never reports pool exhaustion solely because the required owner has exhausted its limit
- **AND** it never dispatches a partial conversation to the other account

### Requirement: Permanent replay refusals terminate without a reconnect loop

A native Codex continuation whose owner is unavailable and whose submitted history cannot safely move MUST terminate repeated automatic recovery for the same failed input. A verified full-context retry MUST remain possible. The proxy MUST avoid reissuing visible output or a tool invocation. Public SDK errors outside this native recovery case MUST retain their existing contract.

#### Scenario: Hard session owner is outside the fixed account scope

- **GIVEN** a hard Codex session resolves to an account outside the request's explicit set of allowed accounts
- **WHEN** selection refuses the session with `hard_affinity_saturated`
- **THEN** the proxy returns the same refusal without repeatedly waiting for capacity, changing the mapping or contacting another account
- **AND** a temporarily unavailable owner within scope keeps its recovery wait

#### Scenario: A retry still requires state on the original account

- **WHEN** the native continuation cannot safely recover on an otherwise available pool
- **THEN** the client receives a bounded, actionable failure explaining how to retry with the original account or supply the necessary full context
- **AND** retrying the same incomplete input never starts a blank conversation

#### Scenario: A partial answer was delivered

- **WHEN** quota fails after a visible event or action
- **THEN** recovery does not send a second generation to another account

## MODIFIED Requirements

### Requirement: Verified full resend can recover from selection-time owner loss

For selection-time recovery the HTTP bridge MUST require a typed pre-output `continuity_owner_unavailable` result and durable proof of the full input. The proxy MUST match the original input prefix against the stored positive item count and fingerprint before projection. A missing owner, policy conflict or incomplete history MUST fail closed. The separately verified native Codex path also covers a live pre-output quota rejection.

#### Scenario: Verify the complete projected conversation

- **WHEN** the proxy evaluates a matching list-shaped input
- **THEN** it removes historical reasoning, completed web search bookkeeping, upstream item IDs and the previous response ID from its validation copy
- **AND** it checks retained tool searches and results against the portable tool search contract
- **AND** generic `internal_chat_message_metadata_passthrough` may contain only a nonblank string `turn_id` unless the native Codex bridge verifies the additional metadata
- **AND** the projected suffix must include a completed nonblank assistant output or refusal followed by fresh nonblank text or valid file or image input, except for the verified native call manifest case
- **AND** each intervening user input sequence must end in a completed assistant answer before the next sequence

#### Scenario: Verify local calls across the original input boundary

- **WHEN** retained intrinsic calls precede a completed assistant boundary
- **THEN** every call requires exactly one terminal completed or failed output in order, including a call at the end of the raw prefix settled at the start of the suffix
- **AND** missing, duplicate, misordered, unmatched and unresolved results fail closed
- **AND** calls and results alone cannot establish that all parallel calls were included

#### Scenario: Validate the entire projected request

- **WHEN** a fresh replay is considered
- **THEN** reject unknown top-level fields, malformed or unknown reasoning configuration, unknown request state, nonportable file schemes and invalid tool choices
- **AND** assistant messages use supported output parts and other supported roles use supported input parts
- **AND** inline data images and HTTP(S) file or image content may remain eligible
- **AND** tools, choices and direct calls must be self-contained with validated shapes and no account dependencies
- **AND** web search filters, context size and approximate location accept only the recognized fields and value types
- **AND** an apply-patch call requires exactly one supported representation, either a strictly shaped discriminated operation or a nonblank legacy patch or input

#### Scenario: Start a single recovery on a new account

- **WHEN** eligibility is proven before output
- **THEN** remove the previous response ID and downstream session and turn aliases, clear hard affinity and exclude the old account
- **AND** bypass initial bridge owner forwarding and submit the complete projection on a new server-namespaced recovery session

#### Scenario: Client-supplied full resend moves from A to B

- **GIVEN** account A owns a completed previous response and its durable row stores the completed input count and fingerprint
- **AND** a follow-up supplies that previous response plus an account-neutral full resend whose retained prefix matches both values
- **WHEN** required-owner selection returns typed `continuity_owner_unavailable` before output
- **THEN** the bridge removes the previous-response anchor and all stale affinity headers
- **AND** excludes account A and submits the complete fresh request once on account B
- **AND** the next turn for the recovered task remains on account B

#### Scenario: Proxy-injected anchor protects an equivalent full resend

- **GIVEN** a hard durable alias resolves a completed response and the incoming full resend matches its retained count and fingerprint
- **AND** the proxy injects that response as the reattach anchor
- **WHEN** required-owner selection returns typed `continuity_owner_unavailable` before output
- **THEN** the same fresh-replay rules apply after the injected anchor is removed

#### Scenario: Verified resend contains owner-bound reasoning

- **GIVEN** a verified full resend contains encrypted reasoning, server-assigned item IDs, and completed web or tool-search bookkeeping
- **AND** its retained assistant and direct-tool content is otherwise complete and portable
- **WHEN** required-owner selection returns typed `continuity_owner_unavailable` before output
- **THEN** the bridge omits the reasoning and search bookkeeping and strips upstream item identities
- **AND** no encrypted content or upstream item identity is sent to account B
- **AND** the validated plaintext projection is submitted once on account B

#### Scenario: Retained request contains account-scoped state

- **GIVEN** a full resend contains a conversation or prompt handle, compaction, encrypted content outside an omitted reasoning item, an opaque account-scoped file/container/vector handle, a nonportable file scheme, hosted or MCP call or tool-choice state, an unknown call type, or an unmatched tool output
- **WHEN** its required owner is unavailable
- **THEN** the request fails with `previous_response_owner_unavailable`
- **AND** none of that state is sent to another account

#### Scenario: Request shape is not completely understood

- **GIVEN** a purported full resend contains an unknown top-level field or malformed/unknown message content
- **WHEN** its required owner is unavailable
- **THEN** replay eligibility fails closed
- **AND** the service does not infer portability from the retained fingerprint alone

#### Scenario: Matching input prefix omits the prior response output

- **GIVEN** the incoming input prefix matches the durable count and fingerprint
- **AND** the suffix contains only a new user message, a direct-call/output sequence without a later completed assistant boundary or a verified native call manifest, partial retained output, or unresolved direct calls
- **WHEN** the required owner is unavailable
- **THEN** replay eligibility fails closed with `previous_response_owner_unavailable`
- **AND** the proxy does not drop the previous-response anchor or send the incomplete transcript to another account

#### Scenario: Owner was selected before a later failure

- **GIVEN** the required owner was selected successfully
- **WHEN** refresh, authentication, WebSocket connection, transport, or timeout fails before output
- **THEN** the request keeps that ordinary failure classification
- **AND** the service does not activate cross-account full-resend recovery

#### Scenario: Durable continuity row has no account owner

- **GIVEN** a durable continuity row proves retained input but has no account owner
- **WHEN** the request is evaluated before account selection
- **THEN** the bridge returns `previous_response_owner_unavailable`
- **AND** it does not treat the missing owner as a typed selector miss or replay on another account

#### Scenario: Failure occurs after visible output

- **WHEN** any part of a response has become downstream-visible
- **THEN** the service does not replay the request on another account
- **AND** it terminates through the existing partial-output failure contract

### Requirement: Quota handoff never weakens hard context ownership

Quota handoff MUST respect previous-response, conversation, provider turn-state and file owners, single-account routing and visible-output boundaries. Only a verified complete resend in the original scope can release a matching response anchor. Unsafe requests MUST fail closed. Disabling deterministic failover MUST prevent cross-account quota recovery for HTTP and stream errors.

#### Scenario: Missing context cannot be invented

- **WHEN** a request contains only a delta, orphan tool outputs, a compacted opaque context, or an account-owned reference
- **THEN** the new handoff does not dispatch a context-stripped request to another account

#### Scenario: A partial response is not replayed

- **WHEN** output is already visible before quota failure
- **THEN** the proxy surfaces the failure without a duplicate cross-account generation

#### Scenario: Disabled failover preserves equivalent error handling

- **WHEN** deterministic failover is disabled and a quota rejection arrives by status or the first stream event
- **THEN** the proxy does not project and dispatch the request on a replacement account
