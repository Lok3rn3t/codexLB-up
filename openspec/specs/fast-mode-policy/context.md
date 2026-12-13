# Fast Mode Policy Context

## Purpose and Scope

Settings → Advanced → Routing provides two independent controls for outbound
requests. **Prohibit Fast Mode** (`prohibitFastMode`) removes `fast` and its
canonical value `priority`. **Prohibit Ultrafast** (`prohibitUltrafastMode`)
removes `ultrafast`. Both default to off. They preserve the selected model,
reasoning effort and all unrelated service tiers.

| Prohibit Fast Mode | Prohibit Ultrafast | Fast request | Ultrafast request |
| --- | --- | --- | --- |
| Off | Off | `priority` | `ultrafast` |
| On | Off | Omit tier | `ultrafast` |
| Off | On | `priority` | Omit tier |
| On | On | Omit tier | Omit tier |

## Decision Rationale

Operators can allow Fast while limiting the use of Ultrafast across the
entire proxy. Each global prohibition takes precedence over API-key policy,
including when a key replaces an explicit client tier.

Policy resolution happens after request-tier writers have run but before
source selection, quota reservation, request logging, and serialization. This
keeps internal routing and accounting aligned with the payload sent upstream.
The shared policy sets a blocked tier to `None` on a typed request or removes
the field from a source-chat dictionary. The outgoing payload omits
`service_tier`, leaving the choice to the upstream service.

## Constraints and Failure Modes

- The policy covers client fields, supported Fast Mode aliases, API-key
  overrides, forwarded requests and dashboard warmup.
- API-key enforcement provenance remains intact even when its resulting
  tier is later removed by the global policy.
- Allowing a tier does not guarantee model or account eligibility. Check
  `actualServiceTier` in the request log for the tier reported by the upstream
  service. An empty value means the upstream attempt reported no tier.

## Examples

With Prohibit Fast Mode enabled, the proxy accepts this harness request.

```json
{"model":"gpt-5.6-sol-xhigh-fast","input":"review this change"}
```

It forwards `gpt-5.6-sol` with `reasoning.effort: "high"` and omits
`service_tier`. An explicit priority request or a key that enforces priority
produces the same omission.

The following request keeps its tier when only Prohibit Fast Mode is on.
Turning on Prohibit Ultrafast removes the tier without substituting Fast.

```json
{"model":"gpt-6.2-sol","input":"review this change","service_tier":"ultrafast"}
```

## Operational Notes

New HTTP requests pick up changes through dashboard cache invalidation.
Direct Codex WebSockets keep both settings from the start of the connection.
Reconnect those clients to apply changes. The info logs
`fast_mode_service_tier_prohibited` and `ultrafast_mode_service_tier_prohibited`
include the request ID and removed value.

## Inspecting service tiers

An operator can pass `tierStatus=matched`, `different` or `unconfirmed` to both `/api/request-logs` and `/api/request-logs/options`. Omit the parameter to include all rows. Unconfirmed means a tier was requested and the response did not identify one. The comparison uses the explicit request and response columns. Legacy service labels and local credit estimates provide no evidence that the provider used a particular tier.

For example, a priority request that returned default matches the different filter even if it completed successfully. An error before the provider replied can leave priority unconfirmed. First upstream event and response creation times are in milliseconds from the admitted attempt for direct HTTP streams. Zero is a measured duration. A null time indicates missing evidence.

Tier filtering reads retained request rows because aggregate demand buckets lack separate requested and actual tiers. Counts have distinct cache entries for each comparison state. The query can take longer over a large history. Select a shorter timeframe to reduce the amount of data read.
