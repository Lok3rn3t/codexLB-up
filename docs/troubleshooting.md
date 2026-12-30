# Troubleshooting

## Usage and quota

**Why does codex-lb still say `rate_limited` when Codex Desktop says the window reset?**
codex-lb refreshes usage on its own schedule and treats upstream samples conservatively. The full policy — refresh cadence, expiry, and why displays can briefly disagree with upstream — is documented in the
[usage refresh policy context](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/usage-refresh-policy/context.md).

**How can I check whether one account can finish a response?**

Use `POST /api/accounts/{account_id}/diagnostic` with account write permission. Each confirmed test consumes real subscription quota. For example, `{"model":"gpt-6.3-astra","serviceTier":"priority","confirmUsage":true}` asks for Fast. Omit `serviceTier` for standard service. The test sends a fixed prompt and discards the text. Check `outcome` for completion and `actualServiceTier` for the provider's report. A missing tier means the speed is unconfirmed. Use Force Probe separately to refresh usage and check recovery.

[Account test policy](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/usage-refresh-policy/context.md#single-account-completion-test) · [Transport limits](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/outbound-http-clients/context.md#account-diagnostic-stream)

## Conversation archive disk usage

**Why is `conversation-archive` large even with recording off?**

Earlier versions kept old recordings indefinitely. Check **Settings → Advanced →
Conversation archive** for the effective switch and its source. Leave it off
unless you need full payloads for diagnosis. In 1.28.0, also check
**Archive full conversations** on individual API keys. Automatic cleanup
defaults to **14 days** even with recording off. For a busy replica, add a
size limit and inspect the estimate before saving. For a full disk that
prevents startup, see the [offline preview](configuration.md#offline-preview).
Keep any recovery copies you need outside the archive directory.

The archive is separate from Codex session recovery. Check
[retention behavior](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/data-retention)
before changing request-log or HTTP bridge retention.

## Streaming

**Codex reports `error decoding response body`.**
Keep the current thread and API key. Check the [stream delivery log](routing.md#interrupted-codex-http-streams)
before repeating a command with side effects. A missing terminal event can
indicate an interrupted upstream response. If the log shows `terminal_written`,
check the connection from the proxy to the client, including reverse proxy
timeouts and compression.

**Codex reconnects when an account reaches its limit.**
One WebSocket reconnect can let Codex send the complete conversation.
Keep the same API key and thread. The next account needs the same model,
the previous answer and any completed tool results. A 429 with
`usage_limit_reached` means every eligible account is out of quota.
Wait for `error.resets_at` when supplied. A 400 with
`previous_response_owner_unavailable` means the proxy cannot verify the
transfer. Keep the thread and retry with the full history or wait for the
owner. Avoid repeating commands with side effects. See the
[recovery conditions](routing.md#codex-quota-recovery).

**On Windows, a socket reset leaves a server waiting for connections to close.**
If a traceback shows `WinError 10054` in `_ProactorBasePipeTransport._call_connection_lost`
and shutdown stalls, use CPython 3.14.11 or a newer compatible patch release.
Stop the old process and keep the same application version, data directory,
encryption key and configuration. For example, a Windows installation of
1.28.0 using uv can start with
`uvx --python 3.14.11 --from "codexLB-up==1.28.0" codex-lb`.
If you also change the application version, follow the
[upgrade guide](distribution.md#upgrading-to-1280) first.
The interpreter change addresses [Windows socket cleanup](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/release-management/context.md#windows-socket-cleanup).
It cannot repair a lost network connection.

**Codex CLI falls back to POST instead of WebSockets.**
Run the [WebSocket verification steps](client-setup.md#verify-websocket-transport). If codex-lb sits behind a reverse proxy, make sure it forwards WebSocket upgrades — see [Remote Access](deployment/remote.md).

**Codex reports `previous_response_not_found` after reconnecting.**
OpenAI can keep an unpersisted response ID on the original WebSocket. On a new socket, a client with the complete conversation can resend its input, the previous output and the next turn together. The proxy preserves that request when the history matches and all its items are portable. A client with only a delta needs its previous response or its own full history. [WebSocket mode](https://developers.openai.com/api/docs/guides/websocket-mode) · [Recovery rules](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/responses-api-compat/context.md#reconnect-with-complete-client-history)

## Fast Mode, Ultrafast, and service tiers

For `gpt-6.3-astra`, `max` selects reasoning effort and `default` denotes standard speed. The current Codex catalog lists Fast as its additional speed tier. See [Astra pricing and model limits](distribution.md#gpt-63-astra).

Codex checks the model catalog before sending a speed. With the bundled Astra catalog,
Codex CLI 0.177.4 sends `priority` for Fast and omits the tier for unsupported Ultrafast.
With a catalog advertising both speeds, the same CLI sends `ultrafast` when selected.

Fast appears as `priority` in the request log. A row with **Requested priority** and an actual tier of `default` means the proxy requested Fast and the upstream service reported standard processing. An empty actual tier means the upstream service did not confirm a tier.

Check **Settings → Advanced → Routing** for **Prohibit Fast Mode** and **Prohibit Ultrafast**. Each switch removes its tier even when an API key enforces it. Reconnect direct Codex WebSockets after changing either switch. [Service tier policy](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/fast-mode-policy/context.md)

Check the actual service tier in the request log. Ultrafast requires an eligible account. For GPT-6.2 Astra and Sol, USD estimates use 3× Standard through February 28, 2027 Pacific time and 6× starting March 1. Inputs above 272,000 tokens use the long-context rates for the entire request. Subscription allowances and credits have their own schedule. [API pricing](https://developers.openai.com/api/docs/pricing) · [Codex subscription usage](https://learn.chatgpt.com/docs/pricing?codex-pricing-speed=ultrafast) · [Responses compatibility](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/responses-api-compat/context.md#ultrafast-processing)

## Checking a Codex mode

Open **Dashboard → View Details** on the relevant request. **Reasoning mode** shows an
observable client selection. **Reasoning effort** shows the active value after policy and
configuration updates. For example, Astra can show **Persistent** with `disabled` or
**Ultra** with `xhigh`. An ordinary `xhigh` or `max` entry alone cannot identify Ultra.

A WebSocket warm-up with `generate: false` may appear just before the actual turn.
In Codex CLI 0.177.4, an Ultra warm-up can contain only `xhigh`. Check the next
request for the delegation marker and the Ultra label.

Use **All service tiers** above the request table to filter the full history. **Tier matches**
includes Fast requests confirmed as `priority`. **Tier differs** includes a `priority` request
that returned `default`. **Tier unconfirmed** means the provider omitted a tier. The absence
of a confirmation does not establish which tier ran. Requests without a requested tier appear
only in the unfiltered view. See the [service tier policy](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/fast-mode-policy/spec.md).

Open **View Details** to compare the requested and returned values. For example,
`gpt-6.3-astra (max, default)` with **Requested priority** means the proxy asked for Fast
with maximum effort and the provider returned the default tier. `ultrafast` affects speed
independently of the Ultra reasoning mode. Use **First upstream event** and **Response created**
to see how early the provider responded. Missing times appear as a dash.

If Persistent stops during a single long response, open **Settings → Advanced → Upstream timeouts**.
Check **Responses stream request budget** for HTTP and WebSocket traffic and
**Session bridge request budget** for bridged HTTP requests. Both default to 7,200 seconds per
request. **Stream idle timeout** separately limits silence between events. Check the client and
any reverse proxy for shorter timeouts. Codex's task budget does not override these limits.

If a mode is missing, check the live catalog and [API key policy](api-keys.md#reasoning-effort-policies).
Refresh any pinned `model_catalog_json` and reconnect the client. Older log rows keep their original effort
and have no mode. See [Codex setup](client-setup.md#ultra-and-persistent-on-gpt-63-astra) and
[mode detection](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/responses-api-compat/context.md#codex-reasoning-modes).

## Old Codex sessions missing after migrating

In Codex CLI 0.178.0, try `codex resume --all` to include other working
directories. Add `--include-non-interactive` for scripted runs. Only consider
[session retagging](client-setup.md#migrating-from-direct-openai-session-retagging)
for clients that still filter by provider.

## Locked out of the dashboard

**The company login is down, or the authenticator for the only administrator is gone.**
Four host commands act on the database directly to re-open local sign-in, reset a password, or turn a sign-in provider off — see
[Company Sign-In and Recovery](sso.md#host-recovery-commands).

## After upgrading, old pods fail every settings read

**Symptom.** The migration succeeded and the new pods are healthy, but pods still running the
previous release answer `500` on anything that loads dashboard settings — sign-in included. The
migration log carries one warning naming `20260912_010000_drop_legacy_dashboard_credentials`.

That release drops three `dashboard_settings` columns that every earlier build still maps, and those
builds load the settings row whole. The database is correct and complete: the same upgrade copied the
dashboard credentials onto the account rows before it dropped the columns they came from, so **do not
re-run or downgrade the migration**. Finish the roll instead — stop the old replicas (scale to zero,
or stop the old colour of a blue/green pair) and let the new ones serve. The upgrade refuses nothing
and needs no second command; the stop is the part that has to happen first, which is why the
[Kubernetes upgrade sequence](deployment/kubernetes.md#upgrading-to-the-release-that-drops-the-legacy-dashboard-credential-columns)
puts it before the migration Job.

---

*Spec: [usage-refresh-policy](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/usage-refresh-policy)*
