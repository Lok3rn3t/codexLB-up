# Responses API Compatibility Context

## Purpose and Scope

This capability implements OpenAI-compatible behavior for `POST /v1/responses`, including request validation, streaming events, non-streaming aggregation, and OpenAI-style error envelopes. The scope is limited to what the ChatGPT upstream can provide; unsupported features are explicitly rejected.

See `openspec/specs/responses-api-compat/spec.md` for normative requirements.

## Admission before dispatch

The local per-account gate can refuse a request before the provider sees it. Only a refusal raised by that gate proves the request was unsent. For example, if A has no free slots, a fresh HTTP turn can use eligible B without dropping its history. An existing file owner still wins. A provider error with the same text or code provides no such proof.

An HTTP bridge preserving an incompatible pending handoff returns a local 503 before enqueue. In the direct WebSocket path the reader can finish while a second turn is waiting for admission. An authorized replay of the first turn must go first. The second turn waits with its existing reservation and heartbeat until creation releases the gate. Closing the session cancels outstanding admission and releases unsent work. The [routing guide](../../../docs/routing.md#codex-quota-recovery) describes the client-visible outcomes.

## Model identity on public stream failures

Some strict clients parse a model before reading the error. A failure that arrives before `response.created` can therefore hide `no_accounts` or a provider error. The public normalizer uses the effective request model until the provider supplies one. It remembers the latest reported value before replacing or masking a response envelope. For example, a stream opened under an alias can report a concrete model in `response.in_progress`. A later failure retains that model. The same handling applies to source-routed streams. Native Codex frames, unparseable source data and accounting keep their original behavior.

## Large Codex requests

The [Codex upload queue](https://github.com/openai/codex/blob/57b32ed83238b3c8fdad56b4049dc4e7534ce341/codex-rs/codex-api/src/endpoint/responses_websocket.rs#L366-L380)
checks the serialized byte count before sending. The proxy advertises the
14 MiB automatic transport budget, capped by its WebSocket receive limit, in
the upgrade response. A 17,653,174-byte request can then switch to HTTP
without sending a generating frame first. The client controls the retry.
The proxy keeps its existing 15 MiB final frame guard and HTTP body limits.
An upgrade proxy that strips the hint, a client that ignores it or a required
WebSocket capability can still leave a turn on the WebSocket path.

For a local HTTP 413, the body limit in the error distinguishes the general
32 MiB budget, including dedicated compact routes, from the 128 MiB Responses
budget. Upstream and intermediary limits are independent. Compact requests
also have their own input trimming and required-state checks. Error text can
identify an inline hosted screenshot without including the data URL or
call ID. See [operator guidance](../../../docs/routing.md#large-codex-requests).

## Answered screenshots during remote compaction

Codex can send a full conversation followed by a `compaction_trigger`
after switching from WebSocket to HTTP. The compact input budget is
independent of the upload limit. A single screenshot message can exceed
that entire budget and stop the history selector before it reaches an
earlier question.

For example, a 17 MB history containing three inline images in one answered
user message can still fit as text. The proxy replaces those image parts
with explicit notes on the compact request. The caption, earlier exchange
and reply remain in order. Regular inference retains the original images.
The compact path still checks required inputs and tool pairs and declines
to transfer a modified history as proof of a complete resend. A screenshot
awaiting a reply can still exceed the compact limit.

## Nested tool schemas on Windows

The [serializer guard in Pydantic Core](https://github.com/pydantic/pydantic/blob/v2.14.4/pydantic-core/src/recursion_guard.rs#L81-L91)
allows less nesting on Windows. With CPython 3.13, 99 nested containers
can already fail during request serialization. A 90-level field budget
leaves space for outer objects. Linux keeps its 200-level budget. For
example, a Windows tool definition with 91 container levels now returns
an invalid-request error naming `tools` before account dispatch.

## Interrupted native HTTP streams

The external subscription route can receive an upstream failure before
the first event or after the HTTP status has been sent. For example, the
upstream can deliver `response.created` and then close. Letting a transport
exception escape the body iterator can truncate the HTTP/1.1 chunk sequence.
Finishing the body gives Codex an observable SSE EOF without inventing a
terminal event. The request log still records the incomplete generation.

Even an empty stream can follow a dispatched POST. Converting an ambiguous
failure into a new HTTP 502 would let Codex apply request retries as well
as stream retries. Existing HTTP rejections and local refusal handling keep
their own paths. The internal owner protocol uses HTTP 200 to acknowledge
reservation ownership. Only the external HTTP writer handles the missing
terminal this way.

Use the ingress `x-request-id` to correlate `responses_stream_terminal_delivery`
with `request_logs.archive_request_id`. After `response.created`,
`request_logs.request_id` can hold the upstream response ID. The delivery
outcome for a handled interruption changes from `exception_before_terminal`
to `ended_without_terminal`. An unrelated body exception can still produce
the former. A completed write cannot prove delivery through a reverse proxy. See
[operator guidance](../../../docs/routing.md#interrupted-codex-http-streams).

## Idle events on direct native HTTP

[Codex 0.179.0](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/codex-api/src/sse/responses.rs#L634-L724)
waits for parsed events. A comment can keep a reverse proxy connection open
while the client times out. A JSON `codex.keepalive` event resets the
client's timer without introducing generated output. For example, a direct
stream with a ten-second interval and a 25-second gap can deliver two
heartbeats before the next model event. The upstream deadline is unchanged.

Bridge admission is provisional. A large image request can be admitted by
the smart policy and then bypass the bridge at its size check. A safe
pre-submit fallback can also occur while the startup read is pending.
The service signals the switch to direct streaming, so the HTTP writer
can start sending heartbeats after the startup probe. A bridge that keeps
the request retains control of timing and capacity waits. The writer drains
any pending read on disconnect and stops its timer at a terminal event.

## Account changes in native Lite conversations

[Codex 0.179.0](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/client.rs#L1393-L1429)
can put namespaced function and custom tool declarations in a leading
`additional_tools` item. Consecutive developer messages, the
`all_turns` reasoning context and UUID correlation fields also travel on
ordinary client requests. Validate these fields separately and run the
existing portability checks on the remaining controls and conversation.
Only complete local tool pairs can travel with the request. A declaration
or a client identity field grants no permission to execute a tool.

For example, the [Code Mode client](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/tests/suite/code_mode_dynamic_tools_tests.rs#L48-L89)
can report progress, call `functions.exec`, collect its result with
`functions.wait` and give an answer. A later question may carry this whole
exchange. Require completed pairs, a subsequent answer, and a unique tool
name and type in the original bundle for each namespaced Code Mode call.
Use normal wire formatting only on the validation copy and final outbound
payload. Local identity and the ordinary bridge classifier keep their
namespace evidence. Unfinished progress cannot prove a completed turn.

The [client's incremental requests](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/core/src/client.rs#L1964-L2027)
may contain just a new user message. A continuation rejected before
`response.created` stays bound to its owner. The proxy can recognize a
separate, unanchored retry on a new WebSocket in the same API key and
thread scope. The previous ID remains valid for explicit continuations.

For example, a zero-output `generate=false` prewarm with empty input and
instructions on the same socket can precede eight initial items, one
completed answer and one rejected follow-up. The client resends ten items.
Reattaching the old ID would discard nine items and force selection back
to the spent account. Match the model, session, thread, turn, original
prefix, all completed outputs and exact new input before projecting the
portable request. A prewarm containing tools or instructions cannot
establish an empty history.

The proof starts with the existing input fingerprint and extends a
fixed-size digest with each subsequent item in order. A projected handoff
keeps the fingerprint of the client's original request for subsequent
checks. Regular replay coverage remains unchanged. No extra transcript is
stored. The evidence is local to the live continuity cache and the
rejection is cleared on the next completion or retirement. Codex can
discover the full resend exceeds the frame limit after reconnecting.
A matching direct HTTP request can use the same proof. A competing
completion prevents retirement of the newer anchor at HTTP dispatch.

After transfer, a client retry can still include the first account's
response identifiers. A process-local cache identifies the original input
by digest, indexed by key scope, model, thread and process session. It
stores at most 4,096 entries for up to one hour. At direct HTTP dispatch
to the replacement, validate the entire request and project only the
transferred prefix. New messages, tool results and the replacement's
reasoning stay intact. A later quota transfer uses the original client
view. Rejected projections and cache misses grant no additional retries.

A bypassed HTTP bridge can issue a local turn token without persisting
a route. An exact retry, including the same token, turn and suffix, can
seed a missing mapping from the thread preference. Existing owners take
precedence. Matching a token's format is insufficient. Refreshing the
token proof does not extend cache lifetime. See
[operator guidance](../../../docs/routing.md#codex-quota-recovery).

## Same-account turn routing after a reset

After repeated failures the bridge can discard an unusable response while
its account remains valid. For example, a registered `http_turn_` token with a
32-character lowercase hexadecimal suffix can route a later request back to
that account. The same applies to `turn_` tokens of that form. The owner epoch,
key scope and expected response and turn anchors fence the clear.

The repository deletes all response aliases, upstream turn state, fingerprints
and pending calls. Only existing local turn aliases in the same key scope
survive. A changed or missing account or a retired owner keeps no aliases.
This does not recover an unknown token, authorize a replay or make uploaded
files portable across accounts.

## Rationale and Decisions

- **Responses as canonical wire format:** Internally we treat Responses as the source of truth to avoid divergent streaming semantics.
- **Strict validation:** Required fields and mutually exclusive fields are enforced up front to match official client expectations.
- **Cursor alias compatibility:** Cursor UI model labels may append reasoning or speed suffixes to GPT-5 slugs; those are normalized to canonical upstream fields before forwarding.
- **No truncation support:** Requests that include `truncation` are rejected because upstream does not support it.
- **Compact as a separate contract:** Standalone compact is treated as a canonical opaque context-window contract, not as a variant of buffered normal `/responses`.

## Constraints

- Public-contract SSE filtering uses the `response.*` and `error` families, so
  diagnostics such as `responsesapi.websocket_timing` cannot interrupt strict
  client event deserializers. For example, a timing diagnostic between a text
  delta and `response.completed` is removed while both standard events remain.
  Native Codex requests retain vendor events; OpenAI-shaped backend requests
  follow public filtering. This does not normalize string-valued
  `response.instructions` or establish full IntelliJ compatibility (Refs #1934).

- Upstream limitations determine available modalities, tool output, and overflow handling.
- `store=true` is rejected; responses are not persisted.
- `include` values must be on the documented allowlist.
- `truncation` is rejected.
- `previous_response_id` is forwarded when `conversation` is absent, but the `conversation + previous_response_id` conflict remains rejected.
- HTTP `/v1/responses` and HTTP `/backend-api/codex/responses` now use a server-side upstream websocket session bridge by default so repeated compatible requests can keep upstream response/session continuity without forcing clients onto the public websocket route.
- Codex-affinity HTTP bridge sessions can optionally use a conservative first-request prewarm (`generate=false`), but that behavior stays behind an explicit switch so production defaults do not pay an extra upstream request unless operators opt in. The switch is the dashboard setting `http_responses_session_bridge_codex_prewarm_enabled` (Settings → Advanced → Session bridge), resolved from the settings-cache snapshot before a session's prewarm lock; its `CODEX_LB_*` environment variable is a deprecated alias that applies only while the dashboard value is unset.
- When operators configure a multi-instance bridge ring, deterministic owner enforcement now applies only to hard continuity keys such as `x-codex-turn-state` and explicit session headers. Prompt-cache-derived bridge keys remain stable for local reuse, but in gateway-safe mode a non-owner replica may tolerate that locality miss and create or reuse a local session instead of failing with `bridge_instance_mismatch`.
- Codex-facing websocket routes now advertise `x-codex-turn-state` during websocket accept and honor client-provided turn-state on reconnect so routing can stay sticky at turn granularity even when the public websocket reconnects.
- HTTP responses routes now also return `x-codex-turn-state` headers so clients that persist response headers can promote later HTTP requests from prompt-cache affinity to stronger Codex-session continuity.
- `/v1/responses/compact` keeps a final-JSON contract and preserves the raw upstream `/codex/responses/compact` payload shape as the canonical next context window instead of rewriting it through buffered `/codex/responses` streaming.
- Compact transport failures fail closed with respect to semantics: no surrogate `/codex/responses` fallback and no local compact-window reconstruction.
- Compact transport may use bounded same-contract retries only for safe pre-body transport failures and `401 -> refresh -> retry`.
- `/v1/responses/compact` is supported only when the upstream implements it.
- `prompt_cache_key` affinity on OpenAI-style routes is intentionally bounded by a dashboard-managed freshness window, unlike durable backend `session_id` or dashboard sticky-thread routing.
- Codex-native direct websocket `/backend-api/codex/responses` treats upstream `previous_response_id` as an ephemeral anchor. If that anchor goes stale, the proxy masks raw upstream details and emits the sanitized canonical `previous_response_not_found` classifier so compatible Codex clients can retry with full local history and no `previous_response_id`. The upstream Codex socket has emitted this condition both with the canonical code and as a parameterless `invalid_request_error` carrying ``Invalid `previous_response_id`.``; both shapes use the same recovery policy.
- Upstream Responses WebSockets use transport ping/pong control frames to detect a black-holed connection without confusing valid application-event silence with an idle turn. Direct and routed connections reuse `proxy_downstream_websocket_idle_timeout_seconds` for this zero-config liveness budget.
- A post-send liveness timeout is delivery-ambiguous. It remains account-neutral, is never transparently replayed, and retires the affected upstream socket so a client retry opens a fresh route without risking duplicated model work or tool side effects.
- An HTTP SSE first-event `stream_idle_timeout` is also account-neutral for health writes. The request may still exclude that account and fail over, but idle silence must not increment `error_count` or move the account into probe/drain.
- HTTP bridge settlement ownership is explicit: `closed` rejects new work but does not imply that a submitter owns existing siblings. Only a liveness-failed send claims whole-deque settlement under the lifecycle lock; otherwise the reader remains responsible for settling pending requests when the transport dies.
- A DRAINING durable row with a live lease is still owned. Foreign `claim_live_session` and local session create must not steal it, including when forced recovery would otherwise run because the owner endpoint is missing; expired or ownerless DRAINING rows remain recoverable.
- Hard-affinity retry-circuit evidence is request-lifecycle evidence: retirement counts only while the bridge still owns an eventless pending request. Idle no-pending retirement remains observable but neutral, so routine socket churn cannot manufacture the first strike for a later real timeout.

## Fast Mode and Service Tiers

codex-lb accepts the OpenAI/Codex `service_tier` field on Responses and Chat
Completions compatible routes. The legacy `fast` spelling is accepted as an
alias and is forwarded upstream as the canonical `priority` tier.

The upstream Codex backend decides the actual tier for each response.
The request log keeps three separate values.

- `requestedServiceTier` records the selected tier after normalization and request policy.
- `actualServiceTier` records the last tier reported by the upstream attempt
  being settled. This can come from an earlier event in that attempt.
- `serviceTier` is the effective billable tier. It falls back to
  `requestedServiceTier` when the upstream attempt omits the actual tier.

For example, a direct or HTTP-bridged WebSocket may retry a priority request
after account A reports `default` and fails before output. If account B succeeds
without reporting a tier, the log for B has a null actual tier and uses
`priority` for pricing. If B reports `default` in `response.created` and omits the
tier in `response.completed`, the log uses `default` for both fields.

Before reusing a direct WebSocket for an independent request with a specific
tier, the proxy checks the current account against the model catalog using
the same eligibility rules as the HTTP bridge. For example, when only B can
serve Fast, a standard request on A can be followed by a priority request on B.
An eligible socket stays open even if its initial routing hint differs.
Requests anchored to a previous response, file or turn keep their owner.
If switching would interrupt a pending response, retry the new request after
the pending response finishes.

If a request is sent with `service_tier: "fast"` or `service_tier: "priority"`
and the completed row shows `requestedServiceTier: "priority"` but
`actualServiceTier: "default"`, codex-lb forwarded the priority request and
upstream chose the default tier. That can happen even when websocket transport
is active.

For OpenCode or Codex-compatible clients, enable Fast Mode by sending a
Responses request with:

```json
{
  "service_tier": "priority"
}
```

Clients that expose Fast Mode as `fast` may keep using that spelling; codex-lb
normalizes it to `priority` before forwarding.

### Ultrafast Processing

Set `service_tier` to `ultrafast` on each Responses request or WebSocket
`response.create`. OpenAI publishes Ultrafast pricing for GPT-6.2 Astra,
GPT-6.2 Sol, GPT-6 Astra and GPT-6.1 Sol. The request log uses the tier
reported by upstream when it is available.
[OpenAI Ultrafast guide](https://developers.openai.com/api/docs/guides/ultrafast-mode)

Account eligibility comes from live or retained per-account upstream catalog
metadata. The bundled bootstrap catalog deliberately does not advertise
Ultrafast. If no account advertises the tier, an explicit Ultrafast request
cannot select an eligible account; API-key enforcement follows the existing
model-capability fallback when the model itself does not advertise the tier.

Send a Responses request with:

```json
{
  "model": "gpt-6.2-sol",
  "input": "Summarize the change.",
  "service_tier": "ultrafast"
}
```

After completion, verify that the response reports
`service_tier: "ultrafast"`. Request logs retain `ultrafast` in the requested,
actual, and effective billable tier fields when upstream confirms it.

### Operator controls for Fast and Ultrafast

In Settings → Advanced → Routing, `prohibitFastMode` removes priority from
supported model aliases, explicit requests and API-key overrides.
`prohibitUltrafastMode` independently removes `ultrafast`. Both default to off.
The proxy omits a blocked `service_tier` field. Direct Codex WebSockets retain
the settings from the start of the connection. Reconnect to apply changes.
See the [policy examples](../fast-mode-policy/context.md) for all four combinations.

API keys can also force the tier for traffic that uses that key. Set the key's
enforced service tier to `priority` or `fast`; both values are stored and
returned as `priority`.

To verify a completed Fast Mode request:

1. `Transport` should be `WS` if you are verifying the websocket Codex path.
2. `requestedServiceTier` should be `priority` when Fast Mode survives request policy.
3. `actualServiceTier` is the upstream result. `default` means upstream did not
   grant priority for that response.

This distinction matters for quota and cost accounting: codex-lb prices the
request from the effective billable `serviceTier`, not from the requested tier
when upstream reports a different actual tier.

## Include Allowlist (Reference)

- `code_interpreter_call.outputs`
- `computer_call_output.output.image_url`
- `file_search_call.results`
- `message.input_image.image_url`
- `message.output_text.logprobs`
- `reasoning.encrypted_content`
- `web_search_call.action.sources`

## Failure Modes

- **Stream ends without a terminal event.** The compatibility route can emit `response.failed` with `stream_incomplete`. For [interrupted native HTTP streams](#interrupted-native-http-streams) the external writer ends the HTTP body and leaves the missing terminal event observable to Codex.
- **Upstream error / no accounts:** Non-streaming responses return an OpenAI error envelope with 5xx status.
- **Compact upstream transport/client failure:** Retry only inside `/codex/responses/compact` when the failure is safely retryable; otherwise return an explicit upstream error without surrogate fallback.
- **HTTP bridge session closes or expires:** The next compatible HTTP `/v1/responses` or `/backend-api/codex/responses` request recreates a fresh upstream websocket bridge session; continuity is guaranteed only within the lifetime of one active bridged session.
- **Multi-instance routing without bridge owner policy:** if operators do not configure a bridge ring or front-door affinity, continuity can still fragment across replicas. With a configured bridge ring, hard continuity keys landing on a non-owner replica are proxy-forwarded to the owner replica; the proxy fails closed only when the owner endpoint or ring membership cannot be resolved or the forward signature fails authentication. Gateway-safe prompt-cache requests may accept locality misses and continue locally instead of forwarding.
- **Codex websocket reconnects:** Reconnect continuity now depends on the client replaying the accepted `x-codex-turn-state`; generated turn-state is emitted on accept for backend Codex routes and echoed back when the client already supplies one.
- **Codex websocket stale previous-response anchors:** Direct backend Codex websocket stale-anchor failures are either replayed transparently from a self-contained full resend or surfaced as a sanitized `response.failed` whose `response.error.code` is `previous_response_not_found`; the error omits `param`, the raw upstream envelope, and the missing `resp_...` id. A connect-time failure uses the same code directly at `error.code`. This includes the parameterless upstream message ``Invalid `previous_response_id`.``. OpenAI-compatible `/v1/responses` websocket clients continue to receive generic `stream_incomplete` masking.
- **Websocket handshake forbidden/not-found:** Auto transport now fails loud on `403` / `404` instead of silently hiding the websocket regression behind HTTP fallback.
- **Upstream websocket stops answering pings:** Pending direct-WebSocket and HTTP-bridge work fails with `upstream_websocket_liveness_timeout`; the account remains healthy and the request is not replayed because upstream acceptance is unknown.
- **Repeated eventless bridge failures:** Two consecutive request-affecting pre-response failures can open the hard-key cooldown. A successful terminal response clears the state; an idle close followed by one real timeout remains only one strike.
- **Invalid request payloads:** Return 4xx with `invalid_request_error`.

## Error Envelope Mapping (Reference)

- 401 → `invalid_api_key`
- 403 → `insufficient_permissions`
- 404 → `not_found`
- 429 → `rate_limit_exceeded`
- 5xx → `server_error`

## Examples

Non-streaming request/response:

```json
// request
{ "model": "gpt-5.1", "input": "hi" }
```

```json
// response
{ "id": "resp_123", "object": "response", "status": "completed", "output": [] }
```

Cursor-style model alias request:

```json
{ "model": "gpt-5.4-mini-high", "input": "hi" }
```

This forwards upstream as `model: "gpt-5.4-mini"` with `reasoning.effort: "high"`.

Retry-circuit accounting example: an idle bridge closes with `pending=0`, then
the next request times out before `response.created`. The idle close is logged
but contributes no failure; the timeout is the first strike. Only another
consecutive eventless pending failure may open the repeated-failure cooldown.

Stale-anchor recovery example: a reconnect sends a tool-output delta with a
recent `previous_response_id`, and upstream answers
``{"type":"error","status":400,"error":{"type":"invalid_request_error","message":"Invalid `previous_response_id`."}}``.
Because the delta cannot stand alone, codex-lb returns a sanitized
`previous_response_not_found` signal on the Codex-native route so the client can
retry once with full local history. If the original request already contained a
self-contained full resend, codex-lb instead reconnects and replays that body
without the rejected anchor.

## Previous-response replay owner fencing

Removing a stale continuation anchor does not make every retained body
portable. Encrypted reasoning, account-scoped items, file references, and
durable bridge operation identities remain owned by the account that first
received them. The proxy records that dispatch owner and requires it on later
HTTP streaming, HTTP bridge, and direct WebSocket selections.

For example, if account A first receives encrypted reasoning and then returns a
pre-visible Trusted Access or authentication failure, account B must never
receive the retained ciphertext. One forced token refresh may replay the body
on account A; permanent failure or owner unavailability fails closed.

Verified recovery installs a replacement body and updates owner state
atomically. A canonical account-neutral replacement clears the owner and may
use normal failover. A verified nonneutral replacement, including a
Responses-Lite full resend, may replay only on the same owner and preserves the
fence.

HTTP bridge tracing archive IDs do not pin neutral requests. A real durable
`operation_id` does pin the request until an explicit operation-rebind path
replaces that identity. Existing file pins and API-key settlement-before-health
ordering remain independent invariants.

Streaming selection authorizes owner compatibility before opening upstream, but
persists a new owner only after dispatch is observed. A transport failure that
is positively classified as pre-dispatch therefore leaves the body unowned and
eligible for its first real dispatch on another account. Ambiguous failures
remain owner-bound.

## Known Client Integrations (Reference)

Third-party agents that consume the `/v1` Responses surface documented by this
capability (rendered guide: `docs/client-setup.md`). These are configuration
examples against the existing contract, not separate compatibility surfaces:

- **OpenCode** — built-in `openai` provider with a `baseURL` override; uses the
  Responses API path so `encrypted_content` / multi-turn reasoning state is
  preserved (Chat Completions custom providers drop it).
- **OpenClaw** — custom provider with `"api": "openai-responses"` against
  `/v1`; Codex-native provider builds may target `/backend-api/codex` instead.
- **Hermes Agent** (Nous Research) — named custom provider with
  `api_mode: codex_responses` against `/v1`; the responses transport carries
  reasoning state across turns like the OpenCode path.

New client guides added to `docs/client-setup.md` should stay configuration-only
examples of this contract; anything needing new proxy behavior requires its own
OpenSpec change first.

## Operational Notes

- Pre-release: run unit/integration tests and optional OpenAI client compatibility tests.
- Smoke tests: stream a response, validate non-stream responses, and verify error envelopes.
- Post-deploy: monitor `no_accounts`, `upstream_unavailable`, compact retry attempts, and compact failure phases, especially on direct compact requests.
- Post-deploy: monitor HTTP bridge reuse/create/evict/reconnect counts and any `previous_response_not_found` or queue-saturation errors on `/v1/responses` and `/backend-api/codex/responses`.
- Post-deploy: monitor `capacity_exhausted_active_sessions`, Codex-session bridge reuse/evict counts, websocket handshake 403/404 rates after the narrower auto-fallback policy, and backend Codex HTTP vs websocket cache-ratio gaps.
- When tracing compact incidents, confirm that request logs and upstream logs show direct `/codex/responses/compact` usage without surrogate `/codex/responses` fallback.
- Post-deploy: monitor `no_accounts`, `stream_incomplete`, and `upstream_unavailable`.
- Post-deploy: monitor `upstream_websocket_liveness_timeout`; recurring failures indicate a host route, VPN, proxy, or intermediary that black-holes established WebSockets.
- Post-deploy: correlate retry-circuit `opened`, `half_open`, and `reset` events with bridge `pending` and `response_events_seen` diagnostics. An idle `pending=0` retirement must not precede an immediate two-failure cooldown.
- Post-deploy: monitor `previous_response_not_found` on `/backend-api/codex/responses`; recurring spikes show repeated continuity failures, which may come from malformed client identifiers, server-side invalidation, or connection lifecycle. Clients should perform the documented full-context retry without `previous_response_id`. Investigate socket-lifecycle remediation only when a separate close-reason, reconnect, or transport diagnostic correlates with the failures.
- Websocket/Codex CLI tier verification runbook: `openspec/specs/responses-api-compat/ops.md`


## HTTP continuation promotion

Healthy native HTTP requests use normal policy. The proxy cannot infer every
client-local WebSocket failure from HTTP alone; it uses its existing 60-second
upstream-connect failure marker as concrete failure evidence. Operator HTTP
pins and size bypasses remain effective. The image bypass keeps requests off the
HTTP session bridge but no longer pins the upstream transport, which is resolved
by ordinary precedence; an `input_image` request keeps upstream HTTP only when
its payload exceeds the WebSocket frame budget or still carries an external
image URL. External-URL detection for that decision recurses the whole input, so
a URL nested inside a tool-output array keeps the pin even though the image
inliner never rewrites it — that is the case where the URL is still external at
the upstream. The inliner and the bridge's post-inline guard still read only
top-level `input_image` items and one level of `content`; closing that is a
separate change. No new retry/session registry.

History-only locality is soft, scoped by the bridge's full API-key identifier,
and hashes the complete first user item plus instructions and model. No client
prompt cache field is overwritten. Identical initial prompts may share an idle
connection, but neither histories nor response anchors are merged; the complete
request is sent each time. Existing hard-continuity paths retain their guarded
incremental replay. Conversation IDs get their own hashed locality and are never
combined with an injected previous_response_id.

Chat keeps the existing stream conversion/usage/error/cleanup pipeline and uses
the bridge only after the source-routing branch. Backend stream=false retains
its native non-streaming upstream contract. No claimed latency percentage:
connection reuse is measured separately from admission and successful transport.

For example, a Chat client sending `[user(task), assistant(answer), user(next)]`
without session headers can open a bridge connection. Appending the next
assistant/user pair reuses that connection while sending the entire new history.
The same initial task under a different API key selects a separate connection.

Chat binds existing settlement ownership signals while advancing its bridged
stream. Predispatch failures and cancellation release origin-owned reservations;
accepted or delivery-ambiguous owner forwards retain their settlement owner.
Context bindings do not span yields because startup probes and consumers may
advance the stream from different tasks.

## HTTP response ownership before delivery

An HTTP response can expose its upstream ID before the detached request-log write finishes. The stream now publishes each authoritative lifecycle ID to the existing bounded process cache before delivering that event, beginning with `response.created` when present. An immediate follow-up can resolve the selected account while the original stream or its log write is still pending. This is same-process owner readiness; it does not promise that an unfinished response is already usable by the upstream provider.

The cache retains its existing API-key partition, session-first lookup and same-key fallback. Durable lookup and unknown-owner rejection remain the miss path. Publication adds no synchronous persistence barrier, registry or cross-replica readiness guarantee, and does not strengthen session identifiers into a new authorization boundary.

Local failure events and locally assigned response IDs are separate facts. `ParsedSseBlock.is_local` identifies generated events; `response_id_is_local` excludes a generated ID even when SDK normalization wraps a real upstream error. These flags remain outside serialized event bytes and survive parsed-payload reattachment. Thus an oversized-frame failure cannot invent an upstream owner, while a real upstream error with a locally assigned ID remains a valid event for timing. The shared HTTP/direct/routed WebSocket normalizer and this provenance contract are owned here; HTTP timing consumes them through the owner dependency. Existing durable-log behavior is unchanged. See the [ownership requirement](spec.md#requirement-observed-http-response-ids-publish-same-process-ownership-before-delivery).

Canonical background JSON acknowledgements with status `queued` or `in_progress` carry the same authoritative response identity as SSE lifecycle events. The lifecycle parser includes both, and the HTTP relay keeps queued events on the parsed path. For example, a two-account request receiving a queued acknowledgement can immediately route a same-process continuation to its known account while its originating log is pending. An in-progress event following token output has the same ownership behavior. The provider still decides whether unfinished work can be continued.

## Detached retirement sweep deadline

Issue #2149 bounds aggregate detached-session lock waiting during request finalization. A sweep shares five seconds: if its first attempt consumes three seconds, the next receives two, and later attempts stop at expiry. Deferred generations remain tracked for later requests and their lifecycle owners. The deadline does not cancel resource-close owners or replace their existing close timeout.

## Routed file transport failover

File operations follow the existing pre-visible unary retry policy. The file client carries typed dispatch provenance through its service adapter so a refused account-proxy connection can retry another eligible account even though credential-safe transport messages omit low-level details. Typed replay eligibility takes precedence over message text: a proxy endpoint named `timeout-primary` must not turn a TLS verification failure into a retry.

For example, an unpinned upload whose account A cannot connect to its proxy can complete through account B, and the resulting file owner pin belongs to B. Finalization of a file pinned to A remains on A. Ambiguous request delivery, body-read failures, and host-wide network failures do not permit cross-account retries.

Finalization may issue several upstream polls within one downstream call. A refused connection on its first poll can still use an eligible fallback account. After a poll has returned `retry` from A, however, a later refused connection must fail the operation on A: the pre-dispatch status of the later request does not undo the earlier poll's account-local progress. This applies even when no file owner pin was found; direct transport polling retains its existing behavior.

## Codex v0.169 continuation compatibility

Native Codex sends input deltas when a previous response anchors their earlier history. The proxy permits anchorless replay only after a known completion proves the full input prefix; an unknown anchor or a previously recorded delta cannot provide that proof. After completed idle upstream loss, close the native downstream with 1012 so the client reconnects and resets its continuation. Public WebSocket behavior is unchanged.

A complete resend ending in a valid agent message can recover on its durable owner, preserving encrypted input and original item shape. This permission never authorizes account switching, replay after visible output, or recovery without a matching prefix and tool-call manifest. For example, a matching stored prefix, settled tool call and encrypted agent message are replayed on the same owner without the stale anchor; an unavailable owner yields an error instead of sending that body elsewhere.

Client and upstream PR evidence is recorded in `openspec/changes/archive/2026-11-16-preserve-codex-reconnect-context/context.md`. No live provider outage is inferred from passing stubbed regressions.

## HTTP fallback fences and complete resend verification

A generated turn-state alias can refer to an older durable record while session
acquisition falls back to a scoped thread or legacy-session key. Planning checks
that destination's known quarantine or abandonment tombstone before injecting an
anchor or trimming the supplied history. Submission retains its final fence
check for evidence that arrives after planning, including a cached miss.

For example, turn-state row T retains a 240-item prefix while thread B has
abandoned that anchor. A verified 244-item resend can reach the original account
with all 244 items and no proxy-injected anchor. If its suffix omits both the
prior assistant output and the exact pending tool-call manifest, it cannot
replace the anchor's context and is refused before upstream dispatch. Explicit
client anchors and other thread/API-key scopes keep their existing contracts;
the recovery does not merge historical durable rows or change the owner.

The fork's baseline already passed all 48 split-record retry cases. They preserve
compatibility coverage; the newly demonstrated regression was an incomplete
quarantined resend dispatched without required prior context. These isolated
tests do not establish the cause of individual production failures.

## Developer input context

Responses normalization preserves developer messages in the input history so a
later previous_response_id continuation can retain their content. Only system
messages are promoted to request-local instructions. Developer messages receive
the same unsupported-reasoning sanitization as other message roles. For example,
permissions provided in an initial developer message stay in the first response
input when the next request supplies only tool outputs. Responses Lite keeps its
existing intact-input contract. Provenance and route regression evidence are in
`openspec/changes/preserve-developer-input-context/`.

### Selected WebSocket anchor coverage

Proxy injection inherits context coverage from the selected completion. Coverage is snapshotted before capability routing and API-key reservation, so concurrent completion cannot change the meaning of an already selected anchor. A client-anchored delta followed by proxy injection remains incomplete for later explicit-anchor replay; the native client receives its canonical recovery error and can resend retained history.

### Reconnect with complete client history

A client can open a new socket on the same account and send the entire conversation without a parent ID. The direct WebSocket path compares the saved input prefix and a SHA-256 digest of the actual completed output. A portable match retains the entire input, including matched parallel tool results. For example, a user question, its verified assistant reply and the next question can go to the new socket together. A file citation, a partial history or a caller-supplied parent keeps its ownership constraints. The proxy records a digest and item count for this check. [WebSocket continuation](https://developers.openai.com/api/docs/guides/websocket-mode)

### WebSocket message-size rejection

An adapter can expose close code `1009` through either a close or an error
message. The proxy reports `payload_too_large` at the existing terminal
boundary. For example, a large first request receives HTTP 400 before public
HTTP commitment, while an already-started response receives its terminal SSE
error. The finalizer releases the request's reservation and response-create
gate, allowing a smaller request to use the same account.

A security-work retry may leave an earlier authorization error on its request
state. If the replacement connection reports `1009`, its size rejection takes
precedence. The error text describes a WebSocket message-size limit because
adapters can also expose this code for local receive limits.
[Upstream close-code fix](https://github.com/Soju06/codex-lb/pull/2539)

## Declared multi-agent source capability

A source model declaring multi_agent_version v2 retains collaboration tools and matching tool choices on both public Responses routes, including trailing slashes. Blank or non-string metadata does not opt in.

See [spec.md](spec.md) and the [change context](../../changes/archive/2026-12-10-preserve-source-namespace-capability/context.md).

## Quota handoff in 1.27.2

A replay-validated complete local conversation can leave a quota-rejected dispatch account before output is visible. Explicit anchors, files, turn state, single-account policy, and visible-output boundaries retain their ownership. Tool-output-only continuations keep the anchor their calls require. Missing or opaque context cannot be invented; clients must retain usable history. See [spec.md](spec.md) and the [handoff context](../../changes/archive/2026-12-10-preserve-context-during-quota-handoff/context.md).

## Codex reasoning modes

The [Codex 0.177.4 resolver](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/protocol/src/openai_models/reasoning_effort.rs)
selects a concrete effort for Ultra. The [client tests](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/core/tests/suite/reasoning_effort_override.rs)
cover changes during a session. [Multi-agent instructions](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/core/src/session/multi_agents.rs)
and long-running task control are client responsibilities.

| Selection on GPT-6.3 Astra | Outgoing effort | Additional evidence |
| --- | --- | --- |
| xhigh | `xhigh` | A plain xhigh value does not identify Ultra |
| max | `max` | Fixed level |
| Ultra | `xhigh` | Explicit mode selection or compatible Codex developer instructions |
| Persistent | `disabled` | Codex supplies its long-running instructions and manages the budget |

An explicit `ultra` uses the effective model's `multi_agent_reasoning_effort` when that
value is an advertised fixed effort. Otherwise the proxy tries `max`, then the last
advertised fixed level, then `medium`. Both modes are excluded from fixed-level candidates.
An unknown model or a source with no declared levels retains the legacy `max` mapping.
A source that shadows a subscription model uses its own metadata. A plain effort, an
automation ping or a key override cannot launch agents or control the calling process.

Codex may retain the initial effort and send `configuration_update` input items.
The latest reasoning update determines the active effort. A direct WebSocket continuation
can inherit the previous selection only when the preceding response ID, model and initial
selection match. A fixed key replaces the baseline and updates. An allowlist checks the
active choice and removes any disallowed effort from replayed settings. See the
[key policy](../api-keys/context.md#codex-reasoning-policy).

The [public Responses beta](https://developers.openai.com/api/docs/guides/persistent-reasoning)
uses a distinct request form on supported endpoints.

```json
{
  "model": "gpt-6.3-astra",
  "input": "Compare the supplied reports and check your conclusions.",
  "reasoning": {"experimental": {"persistent": {"deadline": "24h"}}},
  "tools": [{"type": "clock"}]
}
```

Keep `reasoning.effort` absent in this form. The proxy forwards the deadline and checks it
as Persistent. An incompatible effort or update is a 400 error. A conflicting key is a
403 error. Endpoint access, hosted tools and client continuity remain prerequisites.
The Codex task budget spans calls. It does not change the 7,200-second default per
streaming Responses request or the separate HTTP session bridge budget of the same length.
Model sources must explicitly advertise hosted tools they support.

The dashboard stores an optional observed mode separately from the active wire effort,
requested service tier and returned service tier. A developer marker is a display hint.
It grants no access. A signed owner hop can recover only what remains observable in the
authorized request and key. A plain `xhigh` that arrives without evidence stays unlabeled.
Historical rows retain their original values. See [setup](../../../docs/client-setup.md#ultra-and-persistent-on-gpt-63-astra).

## Portable tool search during recovery

A client search can introduce a function used later in the same conversation. Preserve the query and its returned declarations as an ordered pair when the rest of the full request is independently replayable. A client may omit the default execution or completion fields. Explicit nulls, server execution, incomplete state, private references and mismatched IDs do not qualify. Remove upstream item IDs and retain the call IDs needed to pair the items.

For example, a client may discover an echo function, receive its definition and continue after a completed assistant message. Only the function declaration travels with the conversation. A search carrying a live file handle or an MCP server binding prevents the transfer. A JSON Schema property named `file_id` describes a parameter and is valid within the function schema.

### Repeated outputs after a verified input prefix

Some clients send the prior input, the entire last answer and new input on every turn. Adding the matching response ID already restores that answer upstream. In the HTTP bridge and direct WebSocket paths, keep up to 128 SHA-256 digests of completed assistant messages and supported calls in memory with the live anchor. Prefer a populated terminal output array, falling back to completed item events. A retry or retired anchor drops this evidence. No extra transcript is persisted.

For example, a repeated function call followed by its result needs only the result when the proxy injects the matching anchor. An edited call, a caller-supplied anchor, an opaque item, a message containing file references or a new session without matching evidence cannot use this optimization. Stop at the first unmatched item. Keep the full input for subsequent prefix checks and any eligible fresh replay.

## Retry refusals in native Codex streams

The submission cooldown check runs before reconnect or send. A stale-anchor replay must also claim its captured retry generation before joining the pending queue. A refusal at either check is local to this submission. The timeout code alone cannot distinguish it from a disconnected upstream.

For example, with 11.2 seconds of cooldown left, a blocked continuation receives HTTP 503 with `Retry-After: 12`. After HTTP commitment, the proxy preserves `retry: 12000` for EventSource clients. The single `response.failed` event carries `response.error.headers["Retry-After"] = "12"` for the [Codex error parser](https://github.com/openai/codex/blob/def35dcf1e9d26e96d542cbe87d9db15d088cb6b/codex-rs/codex-api/src/sse/responses_error.rs#L55-L94). The original upstream attempt may have run. This classification does not establish replay eligibility. A fresh request still needs the existing independent proof for HTTP fallback.

## Standalone search with a versioned base URL

Codex can append `alpha/search` to a configured base URL ending in `/v1`. Both `POST /v1/alpha/search` and `POST /backend-api/codex/alpha/search` accept a final slash without redirecting the body. Both paths use the authenticated control handler, including its capability checks, original media type, repeated query parameters and upstream error status. A supported client and model are still necessary for search. See [#2128](https://github.com/Soju06/codex-lb/issues/2128).

## Buffered response events

A native reader can deliver a frame every time it gets the event loop. Installing a waiter before each already buffered read lets a small queue fill even with a fast consumer. Let the pull run inside the heartbeat deadline before attaching a waiter. A quiet read remains shared across heartbeats and teardown retrieves a completed failure even if the caller cancels in the same turn. The burst regression comes from [#2896](https://github.com/Soju06/codex-lb/pull/2896).

## Native HTTP recovery after an owner runs out of quota

A Codex client can send a complete transcript over HTTP while the proxy reuses a WebSocket to the account that owns the last response. A dead end on this path can look like a 502 even with a healthy second account. Blindly dropping the anchor would turn a delta into an unrelated first turn. The bridge checks the durable raw prefix before projection and uses a short-lived digest of the terminal output to recognize the supported native history. The key binds the API key scope, process session, thread, model, durable session, account, input and response. A replacement gets an isolated session. Later full turns can repeat the same projection only when the transferred prefix, completed output and replacement owner match.

For example, A calls two local tools and Codex returns both results. The response, completed call events and durable pending-call manifest must agree. B receives the declarations, developer messages, verified calls and each local result once. There is no synthetic tool execution and no second generation after visible output. A malformed result, an orphan call, a provider turn state or a missing proof prevents the native transfer. Each process can recognize up to 4,096 completed turns and 4,096 transfers for at most an hour. A restart or a different replica may require the original account. The proof cache never reads the diagnostic conversation archive.

For a pinned request the dispatch set remains a single account. The quota check uses the whole eligible set after model, key and routing policy. Subscription rejections observed before output belong only to this attempt. When A and its replacement B both reject it, compare both resets with the measured windows of every eligible account before committing HTTP headers. Choose the latest blocking reset per account, then the earliest known account reset. A stale measurement, healthy alternative or local capacity error cannot justify a pool-wide usage limit.

A terminal native refusal uses status 400 with `previous_response_owner_unavailable` to stop automatic retries of the same incomplete input. A complete retry can still succeed. A verified exhausted pool uses status 429 with `usage_limit_reached`. Public SDK error contracts and ordinary transient transport failures keep their existing handling.

On a reused socket the last successful selection predates the current quota snapshot. Check a pinned continuation before sending. If limits arrive live, carry the rejected owner's deadline across a matching native resend only. Freeze a relative reset when it arrives. A refusal without a trustworthy deadline stops contributing after 60 seconds and never supplies a fabricated reset. Keep each account's own health penalty separate from the deadline reported to the caller.

Codex can interpret a WebSocket `response.failed` as a broken stream even when it names a usage limit. A status-bearing `error` before creation ends that retry sequence. On HTTP the first upstream SSE event can itself be a refusal. When the pool is exhausted, report that status before starting the downstream stream.

### Concurrent first requests

FastAPI can run two synchronous dependency providers on separate threads.
Previously both could see an empty application state. A completed turn on
the first service could then be missing from the second service during
quota recovery. For example, if two keys start the same thread name at
once, each needs its own verified turn on the service used for follow-ups.
The initialization lock protects only the first construction. It leaves
ready requests independent and permits another attempt after a constructor
failure. Evidence remains scoped to each key and application.
