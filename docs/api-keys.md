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

Dashboard → API Keys → Create. The full key is shown **only once** at creation. Keys support optional expiration, model restrictions, and rate limits (tokens / cost per day / week / month).

Keys can also be scoped to specific accounts, so a key draws quota only from the accounts assigned to it:

![API keys with assigned accounts](screenshots/apis-assigned-accounts.jpg)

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
