# API Keys Context

See `openspec/specs/api-keys/spec.md` for normative requirements.

## Request-aware reservation estimate

The admission budget for token and `cost_usd` limits (Requirement
"Request-aware API-key usage reservations") sizes the input side from the
forwarded request payload: `min(utf8_length(serialized_payload_minus_caps), 8192)`.
Two implementation notes keep that value exact while avoiding redundant work on
the hot path:

- **Shared dump.** `ResponsesRequest.to_payload()` is deterministic, so the
  HTTP bridge prepare path computes it once and threads the same dict through
  client-metadata derivation, the forwarded `response.create` frame and
  `estimate_api_key_request_usage(payload, upstream_payload=...)`. The budget,
  frame bytes and input fingerprints are byte-identical to computing each stage
  from its own dump. When the prepare path rewrites the request (replayed
  side-effect tool-call dedupe under `previous_response_id`) the caller's dump
  is discarded and recomputed from the rewritten request, so the forwarded
  frame never carries un-deduped input. Callers that do not hold a dump keep
  the default single-argument form.
- **Early-exit serialization.** Because the estimate is capped at 8192 bytes,
  the estimator returns the cap as soon as it is proven: an `instructions`
  string of 8192+ characters alone suffices (a JSON string literal is never
  shorter than its character count), otherwise the payload is streamed through
  the same `sort_keys`/`ensure_ascii=False` encoder and stopped once 8192 bytes
  have been produced. Sub-cap payloads still yield the exact serialized length.
  The opaque-context checks (`previous_response_id`, `conversation`, file or
  image references) run before either shortcut, so the conservative `None`
  budget is unchanged.

Edge: a lone surrogate (`"\ud800"`) anywhere in the payload used to raise
`UnicodeEncodeError` (HTTP 500) from the full dump. It now raises only when it
sits in a chunk that is actually UTF-8 encoded, i.e. within the first ~8 KiB of
serialized output and not inside a string literal that the length shortcuts
(`instructions` >= 8192 chars, or a single chunk that alone covers the
remaining budget) prove the cap without encoding. Surrogates skipped that way
yield the 8192 cap like any other large payload.

## Expired-limit sweep progress

The hourly fallback sweep pages by increasing limit ID and advances from the last selected row even when a guarded update misses. For example, legacy SQLite text `2026-09-19 10:30:18` can parse to the same datetime as the bound `2026-09-19 10:30:18.000000` without comparing equal in SQL. Retrying that row within one sweep would busy-loop and starve later expired limits.

Each selected row is attempted once per invocation; later batches remain reachable with bounded memory. Exact `reset_at` ownership guards and per-batch commits remain in place. A skipped legacy row is unchanged and may be retried by a future sweep. Timestamp normalization and lazy-reset/reservation compatibility need separate repair; this change guarantees termination rather than silently weakening concurrency guards.

## Codex reasoning policy

Both allowed and fixed reasoning choices accept `persistent`. A key can have one of
these policies at a time. Allowlisting `ultra` authorizes the explicit mode. Native
Codex on Astra resolves Ultra to `xhigh` before sending the request, so that client
needs `xhigh` on its allowlist. Any client that can send `xhigh` can select that
fixed level. Text alone cannot prove which setting a user selected.

For an explicit `disabled` wire effort, the policy checks `persistent`. The public
experimental deadline is checked the same way without inserting a wire effort.
Later configuration updates are rechecked before dispatch. The signed internal
bridge receives a normalized payload and verifies its signature before observing
the result. The proxy never forwards the internal policy state as model input.

See [request examples](../responses-api-compat/context.md#codex-reasoning-modes)
and [key configuration](../../../docs/api-keys.md#reasoning-effort-policies).

## Per-key purchased-credit budgets

A `credits` limit uses the published [purchased-credit reference](https://learn.chatgpt.com/docs/pricing#token-rates) independently of plan-specific allowances, USD prices and pooled account usage. Keep local limits in whole credits at the API boundary and use 100,000,000 units per credit in the ledger. This represents the smallest fractional rate in the reference table without rounding each response. Fast on GPT-6.3 Astra at 100,000 uncached input and 100 output costs 40.2 credits. A one-credit reservation admits that request and blocks a follow-up once it settles.

Store the requested tier with the admitted model and reservation time. The GPT-6.2 Astra and Sol Ultrafast multiplier changes from 3 to 6 on March 1, 2027 at 08:00 UTC. A rebuild groups complete token reports by key, model, requested tier and pricing period. It skips warmups and partial usage. Missing prices block only the affected credit rules. Historical rows without a requested tier use Standard.

Drain incoming work, close pending credit reservations, back up the database and stop every writer before upgrading or downgrading. The conversion preserves whole counters without repricing earlier logs. Older processes interpret the same columns in different units. A downgrade truncates fractions. See the [operator guide](../../../docs/api-keys.md#upgrade-and-rollback).

## Resetting limit counters

Writers can select one or several keys that have limit rules. The confirmation lists the names and key prefixes. Each confirmed key gets its own `PATCH /api/api-keys/{key_id}` containing only `{"resetUsage":true}`. The server zeros all current rule counters and recalculates reset dates. Existing key material, rule definitions and historical request totals survive.

For example, if two resets succeed and a third fails, refreshing the list shows both successes. Retry only the failed key after checking its current counters. The batch makes at most four requests at once and never automatically retries a failed reset. See [#2492](https://github.com/Soju06/codex-lb/issues/2492).

Before sending resets, refresh the list and recheck selected IDs, names, prefixes and limit rules. A changed selection requires another confirmation. Closing the page or losing write access stops queued work. Requests already sent may still finish.

## Account quota reset synchronization

A key assigned to one account can opt in to reset with that account. The policy matches account quota durations and supplements the key's own schedule. For example, an early 5h quota reset clears that key's 5h credit counter when observed but leaves its weekly credit counter intact. A new assignment or enabling the option establishes a fresh boundary without clearing prior usage. Repeated provider observations are guarded by a per-limit boundary and the usual reservation reset-deadline checks. If the account does not report a matching window, the key's own timer still provides its regular reset.
