# API Key Authentication

API key auth is **disabled by default**. In that mode, only local requests to the protected proxy routes can
proceed without a key; non-local requests are rejected until proxy authentication is configured. Enable it in
**Settings → API Key Auth** on the dashboard when clients connect remotely or through Docker, VM, or container
networking that appears non-local to the service.

When enabled, clients must pass a valid API key as a Bearer token:

```
Authorization: Bearer sk-clb-...
```

## Protected routes

The protected proxy routes covered by this setting are:

- `/v1/*` (except `/v1/usage`, which always requires a valid key)
- `/backend-api/codex/*`
- `/backend-api/transcribe`

## Creating keys

Dashboard → API Keys → Create. The full key is shown **only once** at creation. Keys support optional expiration, model restrictions, and windowed rate limits for tokens, cost, or credits.

Keys can also be scoped to specific accounts, so a key draws quota only from the accounts assigned to it:

![API keys with assigned accounts](screenshots/apis-assigned-accounts.jpg)

## Investigate a key with full conversation recording

In the create or edit dialog, enable **Archive full conversations** for a key you are investigating. With global recording disabled, only opted-in keys produce archives of supported Codex Responses and compact traffic. The policy applies to newly authenticated requests and later accepted WebSocket turns. The archive files include the internal API key ID (`api_key_id`), which can be used to filter records for an investigation.

![Per-key conversation recording](screenshots/key-archive-after.jpg)

The archive contains sensitive prompt and response content. Configuring this policy requires API key write and conversation read permissions. Disable recording when finished. Existing records follow the shared [archive cleanup policy](configuration.md#conversation-archive). See the [API key specification](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/api-keys).

## View usage by period

On **APIs**, select a key and choose **Usage period**. The default is **7 days**.
Choose **30**, **60** or **90 days** to update the request and token totals,
cost by account and trend charts together. Changing the period leaves the
key's limit counters and reset schedule unchanged.

The dashboard excludes warm-ups. Complete hours can still appear after request
logs expire because the proxy keeps hourly totals. For a partial hour at the
edge of the period, only retained log entries count.

The dashboard endpoints `GET /api/api-keys/{key_id}/usage` and
`GET /api/api-keys/{key_id}/trends` accept `days=1` through `days=90`.
Both default to seven days. The existing `/api/api-keys/{key_id}/usage-7d`
endpoint still returns seven days.

## Reset limit counters

On **APIs**, select a key and choose **Reset limit counters**. For several keys choose **Bulk reset counters**, select the keys and review the names and count before confirming. The same controls are available in **Settings → API Keys**. Only keys with limits appear in the selection.

If a selected key changes, review the updated list and confirm again. Leaving the page or losing write access stops the queue. Requests already sent can still complete.

The reset clears all current limit counters on each selected key and recalculates its reset dates. The secret, configured rules, request history and lifetime totals stay intact. If a batch partially succeeds, review the failed names and retry only those keys.

When exactly one account is assigned, enable **Reset limits with the assigned account** in the key editor to also reset local counters when the account begins a confirmed new quota window. The option starts off. A 5h account reset resets only 5h key rules, a 7d reset applies to both weekly and 7d rules, and a 30d reset applies to monthly rules. Local timers remain the fallback when the account does not report a matching window. Changing the assignment or enabling the option preserves current consumption; a confirmed later reset is needed.

## Credit limits

A `credits` rule sets a local spending limit for one API key. It uses the [published Codex purchased-credit rates](https://learn.chatgpt.com/docs/pricing#token-rates). It never buys or redeems credits. The provider manages your actual subscription balance separately.

The proxy reserves estimated usage before dispatch. When both token counts arrive, it charges the measured input and output, discounts cached input and releases the estimate. A failed or incomplete response can still report both counts. For ordinary Responses requests, partial reports release the estimate. [Image batches](client-setup.md#image-generation-and-edits) account for reported tokens separately. A response already in progress can exceed the limit. For example, 100,000 uncached input tokens and 100 output tokens on GPT-6.3 Astra Fast cost 40.2 local credits. With a one-credit limit, the next request is blocked.

The model, requested tier and time at admission determine the rate. Standard uses the base rate and Fast (priority) uses 2×. GPT-6.2 Astra and Sol Ultrafast use 3× until March 1, 2027 at 08:00 UTC and 6× thereafter. GPT-6 Astra and GPT-6.1 Sol Ultrafast use 6×. The local table in `app/core/usage/credit_pricing.py` excludes plan-specific promotions. A credit rule rejects unpriced combinations such as GPT-6.3 Astra Ultrafast or Flex. Other limit types are available for those requests.

Limits are whole credits. Usage accumulates to eight decimal places. For fractional usage, `GET /v1/usage` returns exact strings in `current_credits` and `remaining_credits`. The dashboard API adds `currentCredits`. Legacy fields keep whole units and round usage down. For example, 0.625 of one credit leaves 0.375. The dashboard and Codex quota percentage use exact counters.

Adding a rule reconstructs the active window from this key's metered request logs. It skips warmups and partial reports and uses the logged model, requested tier and request time. A missing tier means Standard. Unknown rates on metered history require a usage reset or a different limit. Changing only the maximum preserves consumption.

### Upgrade and rollback

1. Back up the database and pause incoming traffic. Drain in-flight requests and finish or release pending credit reservations using the old version.
2. Stop all writers, including other replicas. Run the migration once. Mixed versions use incompatible counter units. The migration stops before conversion if pending credit reservations or unsafe values remain.
3. Start the upgraded replicas together. Existing whole values carry over once. The upgrade does not recalculate earlier usage. Review existing credit limits before resuming traffic because they now take effect.
4. To downgrade, drain and stop all writers again. Downgrade the schema before starting old processes. Downgrade discards fractions. Restore the backup to return to the pre-upgrade state.

## Looking up a single model

Use `GET /v1/models/{model_id}` with the same key as `GET /v1/models`. The response is the matching OpenAI model object, including any advertised speed tiers and context window overrides. A source model ID can contain slashes. An unavailable ID returns `404 model_not_found`, including when the key cannot see the model. No generation runs during lookup.

Some Codex shell models have the upstream API flag turned off. The key editor marks them **Explicit selection only**. Select the exact model in the key's restrictions to include it in that key's public catalog. The unrestricted catalog omits these entries. Check that the selected account can actually use the model.

See the [model catalog specification](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/model-catalog-compat/spec.md).

## Reasoning effort policies

A key can either enforce one reasoning effort or allow a selected non-empty set of client-requested efforts.
Leave the allowed-efforts selection empty to keep the existing unrestricted behavior. A request that explicitly
sets an effort outside its key's allowlist receives a `403 reasoning_effort_not_allowed` response. Requests that
omit a reasoning effort continue to use the model or upstream default.

The policy evaluates the effort selected by the client, including supported model aliases such as `-xhigh`.
The proxy checks the effort it receives before mapping a mode to the model's wire value.
For example, permitting `max` alone rejects an explicit `ultra` selection. The native CLI may
already have converted Ultra to `xhigh` on Astra. Allow `xhigh` for those requests. This
also permits ordinary `xhigh`. Text in a developer message never grants extra access.

Choose `persistent` to allow explicit Persistent requests, Codex's `disabled` sentinel
and the public persistent deadline. The latest reasoning configuration update controls the
current turn. A fixed key overrides effort updates. Combining a public deadline with
a client effort returns HTTP 400. A conflicting fixed key returns HTTP 403.

A fixed effort sets the request value. Enable [Ultra or Persistent in Codex](client-setup.md#ultra-and-persistent-on-gpt-63-astra)
to use the client's delegation or continuation behavior. The service tier is a separate control.

![API key reasoning-effort policy](screenshots/apis-reasoning-efforts.jpg)

For wiring keys into each client, see [Client Setup](client-setup.md).

---

*Spec: [api-keys](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/api-keys)*
