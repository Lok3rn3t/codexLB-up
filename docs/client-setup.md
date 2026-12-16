# Client Setup

Point any OpenAI-compatible client at codex-lb. If [API key auth](api-keys.md) is enabled, pass a key from the dashboard as a Bearer token.

Model availability is discovered from the upstream Codex model catalog and can vary by account plan, workspace, rollout, and upstream deprecation state. Prefer the live `GET /v1/models` or `GET /backend-api/codex/models` response over a copied static table when configuring clients or API-key model allowlists.

The [Images API](#image-generation-and-edits) can serve `gpt-image-*` models
even when the catalog omits them. See the
[Images API example and troubleshooting notes](https://github.com/Lok3rn3t/codexLB-up/blob/f10cdd7b8cdef6a55fdd3a30ccd4d8b19fa15561/openspec/specs/images-api-compat/context.md#model-discovery-and-direct-api-example).

The examples use GPT-6.3 Astra and related models from the fork's bundled
catalog. For example, `gpt-6.3-astra` and `gpt-6.2-astra` default to 272,000
input tokens. `gpt-6.2-sol` and `gpt-6.1-terra` default to 500,000. Check the
[live context window](#opting-into-the-872k-context-window) before raising a limit.

| Client | Endpoint | Config |
|--------|----------|--------|
| [Codex CLI](#codex-cli-ide-extension) | `http://127.0.0.1:2455/backend-api/codex` | `~/.codex/config.toml` |
| [OpenCode](#opencode) | `http://127.0.0.1:2455/v1` | `~/.config/opencode/opencode.json` |
| [OpenClaw](#openclaw) | `http://127.0.0.1:2455/v1` | `~/.openclaw/openclaw.json` |
| [Hermes Agent](#hermes-agent) | `http://127.0.0.1:2455/v1` | `~/.hermes/config.yaml` |
| [OpenAI Python SDK](#openai-python-sdk) | `http://127.0.0.1:2455/v1` | Code |

## Codex CLI / IDE Extension

`~/.codex/config.toml`:

```toml
model = "gpt-6.3-astra"
model_reasoning_effort = "xhigh"
model_provider = "codex-lb"

[model_providers.codex-lb]
name = "OpenAI"
base_url = "http://127.0.0.1:2455/backend-api/codex"
wire_api = "responses"
supports_websockets = true
supports_standalone_web_search = true # requires codex-lb >= 1.22.0
# env_key = "CODEX_LB_API_KEY"  # Enable for a protected proxy
# requires_openai_auth = true  # For clients that also require OpenAI sign-in
```

### Ultra and Persistent on GPT-6.3 Astra

Use a current Codex client and check that the live model catalog lists the mode for your account.
In the [desktop app](https://learn.chatgpt.com/docs/long-running-work?surface=app#app-use-persistent-mode),
turn on **Settings → General → Persistent mode**, select **GPT-6.3 Astra**, then select **∞** next to the reasoning slider.
Look for **Persistent** in the picker before starting the task. On supported models in the app,
`/persistent` and `/goal` also enable the mode.

For an existing Codex CLI provider, choose one of the following commands.
These overrides last for the current invocation. They were tested with
[Codex CLI 0.178.0](https://github.com/openai/codex/releases/tag/rust-v0.178.0)
against an isolated proxy.

```sh
codex -m gpt-6.3-astra -c 'model_reasoning_effort="max"'
codex -m gpt-6.3-astra -c 'model_reasoning_effort="ultra"'
codex -m gpt-6.3-astra -c 'model_reasoning_effort="persistent"'
```

To keep a selection, set `model = "gpt-6.3-astra"` and one `model_reasoning_effort` value
above the provider table in your Codex configuration. Optional `service_tier = "fast"`
requests priority processing independently of the effort. [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra)
supports Fast. Check the current catalog for [Ultrafast eligibility](https://learn.chatgpt.com/docs/agent-configuration/speed).
The service tier returned by the provider can differ from the one requested.

| Client choice | Typical Astra request | Meaning |
| --- | --- | --- |
| `xhigh` or `max` | The selected effort | Fixed reasoning depth |
| `ultra` | `xhigh` with proactive delegation instructions | Codex can delegate work when appropriate |
| `persistent` | `disabled` with long-running instructions | Codex manages time and continuation |

Selecting a mode in Codex enables its client behavior. A proxy override alone cannot launch
subagents or keep a disconnected client running. A task can finish early, use more tokens or stop
at an account limit. The bundled Astra budget is 24 hours with a 12-hour refresh interval.
Live model availability, client capabilities and instructions still apply.

One task can span many requests. By default, the proxy allows two hours (7,200 seconds)
for **each streaming Responses request** over HTTP or WebSocket. The HTTP session bridge
also defaults to two hours per request. A long task can continue across shorter requests.
For a single stream that stops early, review [request timeouts](troubleshooting.md#checking-a-codex-mode).

For the separate [public Responses API beta](https://developers.openai.com/api/docs/guides/persistent-reasoning),
an eligible endpoint accepts `reasoning.experimental.persistent.deadline` set to `"24h"`
with `tools: [{"type":"clock"}]` and no `reasoning.effort`. Verify endpoint support before using
hosted tools or background execution. The subscription proxy cannot grant access to these features.

See [key policy](api-keys.md#reasoning-effort-policies), [troubleshooting](troubleshooting.md#checking-a-codex-mode)
and the [mode contract](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/responses-api-compat/context.md#codex-reasoning-modes).

### Native web search

`supports_standalone_web_search = true` declares that the custom provider supports
Codex's standalone search endpoint; it requires codex-lb >= 1.22.0.
Custom providers default this capability to `false`, so `--search` alone may not
make native search available. Use `codex --search` for live search in one session,
or set `web_search = "live"` at the top level of `config.toml` for a persistent
preference. This provider capability is separate from the experimental
`[features].standalone_web_search` flag; enabling that feature flag is not part
of this setup. The Codex version and selected model must also support standalone
search. See [OpenAI's web-search documentation](https://learn.chatgpt.com/docs/web-search)
and the [standalone search proxy specification](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/responses-api-compat/spec.md#requirement-standalone-codex-web-search-is-forwarded-faithfully).

Both `POST /v1/alpha/search` and `POST /backend-api/codex/alpha/search` accept a trailing slash. Keep the same API key and base URL as your Responses requests. The [standalone search routes](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/responses-api-compat) share the same access checks and upstream handler.

### Opting into the 872k context window

The bundled GPT-6.3 Astra has a 272,000-token default input budget with an 872,000-token
maximum. codex-lb advertises both — `context_window` and `max_context_window`
on `GET /backend-api/codex/models` — and the Codex CLI stays on the default
until you raise it in `~/.codex/config.toml` (top level, before any
`[section]` header):

```toml
model_context_window = 872000
```

- Values above `max_context_window` are clamped to it: `model_context_window =
  1000000` resolves to 872,000 and does not unlock a 1M window.
- Leave `model_auto_compact_token_limit` unset. Codex auto-compacts at 90% of
  the resolved window — 784,800 tokens here — and clamps any larger configured
  value down to that, so setting `900000` is a no-op. Set it only to compact
  *earlier*.
- Check [pricing and credit accounting](distribution.md#gpt-63-astra) before
  raising the input budget. Long requests can use more credits.

These keys configure Codex CLI. The OpenCode and OpenClaw examples use each
model's default budget. Check your live catalog for account-specific limits.

### Daybreak Blue profile (Trusted Access)

Use a separate provider for authorized defensive cybersecurity work. The
ordinary `codex-lb` provider above must remain free of the capability header;
adding it there would classify every request as requiring the restricted pool.

First add this opt-in provider to the same machine-local
`~/.codex/config.toml`:

```toml
[model_providers.codex-lb-daybreak-blue]
name = "OpenAI"
base_url = "http://127.0.0.1:2455/backend-api/codex"
wire_api = "responses"
env_key = "CODEX_LB_API_KEY"
supports_websockets = true
requires_openai_auth = true
http_headers = { "X-Codex-LB-Required-Capability" = "trusted_cyber" }
```

Then create `~/.codex/daybreak-blue.config.toml`:

```toml
model = "gpt-5.6-sol"
model_provider = "codex-lb-daybreak-blue"
```

Activate it explicitly for the task or orchestration root that needs the
restricted route:

```bash
export CODEX_LB_API_KEY="sk-clb-..." # key from the dashboard
codex --profile daybreak-blue
codex exec --profile daybreak-blue "<authorized defensive task>"
```

Current Codex versions load named profiles from sibling
`<profile>.config.toml` files; legacy `[profiles.<name>]` tables are no longer
selected. Provider and profile keys are machine-local, so a project
`.codex/config.toml` cannot activate this route. See the official
[Codex profile documentation](https://learn.chatgpt.com/docs/config-file/config-advanced#profiles).

The static header is an authenticated routing requirement, not a grant. Use
this profile only when the selected identity and ChatGPT workspace or API
organization/project are already approved for the intended Codex product
surface. The dedicated provider always supplies a Codex LB API key because
unauthenticated capability carriers are rejected even on a local deployment.
When the capability header is present, Codex LB validates that key for the
request even if global API-key auth is disabled; ordinary requests without the
header keep the deployment's normal auth behavior. Current Codex clients may
fall back from WebSocket to HTTP even when `supports_websockets = true`, and
static provider headers also accompany control and Images requests. Codex LB
authenticates capability-bearing HTTP and non-Responses WebSocket requests and
then rejects them with `required_capability_transport_unsupported` before
account selection or upstream dispatch. This includes Responses/compact HTTP
fallback, Codex control, admission, warmup, files, transcription, Chat
Completions, Images, reset-credit consume, and Live WebSockets; Chat Completions
is guarded defensively if a provider client reaches that equivalent routing
sink. Authenticated `/models` initialization and local API-key usage or
reset-credit listings remain available because they do not route an upstream
account. Restore direct Responses WebSocket availability
instead of removing the carrier or retrying through ordinary HTTP. Codex LB
narrows a direct WebSocket turn's first and later account selections to eligible accounts already marked
`security_work_authorized`; if none are available, it fails closed without
ordinary fallback. Selecting `gpt-5.6-sol` by itself does not activate this
path, and a Daybreak alias may resolve to that same underlying model. See
OpenAI's
[Trusted Access guidance](https://developers.openai.com/api/docs/guides/safety-checks/cybersecurity#authorized-access-and-agentic-workflows).

Complete inert examples are available as
[`config.toml`](examples/codex/config.toml) and
[`daybreak-blue.config.toml`](examples/codex/daybreak-blue.config.toml). To
roll back, stop using `--profile daybreak-blue`, remove the profile file, and
optionally remove only the `codex-lb-daybreak-blue` provider block. No server or
database change is required.

This documented `requires_openai_auth = true` setup makes the provider eligible
for Codex's built-in `$imagegen` tool, but the Daybreak carrier is intentionally
rejected on the Images HTTP routes before their ordinary account-routing
pipeline. Consequently `$imagegen` fails closed inside the Daybreak profile;
do not remove the carrier to make it work during a restricted task. Use the
ordinary provider only for separate work that does not require Daybreak
routing. Provider configurations that intentionally skip OpenAI login have a
different eligibility path; see the [Images compatibility context](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/images-api-compat/context.md#codex-provider-eligibility).

### WebSocket transport

Optional: pin native upstream WebSockets for Codex streaming while keeping `codex-lb` pooling.
The upstream stream transport is a dashboard setting: Settings → Routing → Upstream stream
transport (`auto`, `http`, or `websocket`). It applies without a restart and is the only place
this value is configured; there is no environment variable for it.

`auto` is the default and uses native WebSockets for native Codex headers or models that prefer them.

If the [HTTP bridge refuses a retry](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/responses-api-compat/context.md#retry-refusals-in-native-codex-streams)
during cooldown or after another turn has claimed recovery, respect the HTTP 503
`Retry-After` delay in seconds. A stream that has already started signals
`response.failed` with an SSE `retry` value in milliseconds. Check whether the
original turn completed before resubmitting work with side effects.

Note: Codex itself does not currently expose a stable documented
`wire_api = "websocket"` or WebSocket-only provider mode.
`supports_websockets = true` enables WebSocket attempts but does not disable
HTTP fallback. Removed `responses_websockets` feature flags are not a
fail-closed transport control.

Upstream websocket handshakes automatically honor standard proxy environment variables when they are
present. `wss://` handshakes check `wss_proxy`, `socks_proxy`, `https_proxy`, and `all_proxy`;
plain `ws://` handshakes also check `ws_proxy` and `http_proxy`. Set
`CODEX_LB_UPSTREAM_WEBSOCKET_TRUST_ENV=false` only when websocket handshakes must bypass those
environment proxies and connect directly.

### With API key auth

When [API key auth](api-keys.md) is enabled, set `CODEX_LB_API_KEY` in the
environment of the process starting Codex. Edit the existing provider
table instead of declaring it twice. For clients that also require OpenAI
sign-in, set `requires_openai_auth = true` in the same table.

```toml
[model_providers.codex-lb]
name = "OpenAI"
base_url = "http://127.0.0.1:2455/backend-api/codex"
wire_api = "responses"
env_key = "CODEX_LB_API_KEY"
supports_websockets = true
supports_standalone_web_search = true # requires codex-lb >= 1.22.0
```

```bash
export CODEX_LB_API_KEY="sk-clb-..."   # key from dashboard
codex
```

### Verify WebSocket transport

Use a one-off debug run:

```bash
RUST_LOG=debug codex exec "Reply with OK only."
```

Healthy websocket signals:

- CLI logs contain `connecting to websocket` and `successfully connected to websocket`
- `codex-lb` logs show `WebSocket /backend-api/codex/responses`
- `codex-lb` logs do **not** show fallback `POST /backend-api/codex/responses` for the same run

If you run `codex-lb` behind a reverse proxy, make sure it forwards WebSocket upgrades — see [Remote Access](deployment/remote.md).

### Migrating from direct OpenAI (session retagging)

`codex resume` filters by `model_provider`; old sessions won't appear until you re-tag them. Use the built-in retag command instead of editing Codex files by hand; see [Codex session retagging](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/runtime-portability/context.md#codex-session-retagging) for backups, Docker, WSL, and rollback details.

```bash
# Preview what will change first.
codex-lb codex-sessions retag --from openai --to codex-lb --dry-run

# Then close Codex/Codex CLI and apply the retag.
codex-lb codex-sessions retag --from openai --to codex-lb --yes
```

| Dry run (Docker) | Apply (Docker) |
|:---:|:---:|
| ![retag dry run in Docker](screenshots/codex-session-retag-docker-dry-run.png) | ![retag apply in Docker](screenshots/codex-session-retag-docker-apply.png) |

| Dry run (WSL) | Apply (WSL) |
|:---:|:---:|
| ![retag dry run in WSL](screenshots/codex-session-retag-wsl-dry-run.png) | ![retag apply in WSL](screenshots/codex-session-retag-wsl-apply.png) |

## OpenCode

[Download opencode.json](examples/opencode.json) or merge the `providers.codexlb`
entry below into `~/.config/opencode/opencode.json`. Set `CODEX_LB_API_KEY` in the
environment that starts OpenCode. Replace the loopback address if the proxy
runs elsewhere. Keep your existing OpenAI login and other provider settings.

This example uses the [OpenCode 2.5.1](https://github.com/anomalyco/opencode/releases/tag/v2.5.1)
[provider format](https://opencode.ai/docs/providers/) and the Responses
adapter. The `codexLB` entries in `/models` use the limits shown below.
Remove models your key cannot access. The output limit is a client setting.

Use the [variant selector](https://opencode.ai/docs/models/#variants) to change
the reasoning effort for the selected model. For a single command, append
`#` and the effort to its OpenCode name.

| Model | Fixed reasoning efforts | Additional codexLB mode aliases |
| --- | --- | --- |
| GPT-6.3 Astra | `low`, `medium`, `high`, `xhigh`, `max` | `ultra`, `persistent` |
| GPT-6.2 Astra and Sol, GPT-6.1 Sol and Terra, GPT-6 Astra and Sol | `low`, `medium`, `high`, `xhigh`, `max` | `ultra` |
| GPT-6 Luna | `low`, `medium`, `high`, `xhigh`, `max` | None |

Each variant sets a single `reasoningEffort` and keeps `reasoningSummary` at
`detailed`. The separate Max and Persistent entries are shortcuts for Astra 6.3.

!!! note "What Ultra does"
    [Codex](https://developers.openai.com/codex/models/) offers Ultra in its
    reasoning picker. On GPT-6.3 Astra, Codex [resolves Ultra to xhigh](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/protocol/src/openai_models/reasoning_effort.rs#L8-L38)
    and [enables proactive delegation](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/core/src/session/multi_agents.rs#L122-L123).
    OpenCode sends the selected alias to codexLB-up. The proxy translates
    the effort for the upstream model. OpenCode still controls its own tools,
    subagents and task lifetime. Direct OpenAI API users should follow the
    [model's supported effort list](https://developers.openai.com/api/docs/models/gpt-6.3-astra).

```sh
opencode run --model "codexlb/gpt-6.3-astra#max" "Reply with OK"
```

```json
{
  "$schema": "https://opencode.ai/config.json",
  "providers": {
    "codexlb": {
      "name": "codexLB",
      "package": "@opencode/ai/providers/openai/responses",
      "env": ["CODEX_LB_API_KEY"],
      "settings": {
        "baseURL": "http://127.0.0.1:2455/v1",
        "apiKey": "{env:CODEX_LB_API_KEY}"
      },
      "models": {
        "gpt-6.3-astra": {
          "name": "GPT-6.3 Astra · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" },
          "limit": { "context": 272000, "output": 65536 },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } },
            { "id": "ultra", "settings": { "reasoningEffort": "ultra", "reasoningSummary": "detailed" } },
            { "id": "persistent", "settings": { "reasoningEffort": "persistent", "reasoningSummary": "detailed" } }
          ]
        },
        "gpt-6.3-astra-max": {
          "modelID": "gpt-6.3-astra",
          "name": "GPT-6.3 Astra Max · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" },
          "limit": { "context": 272000, "output": 65536 }
        },
        "gpt-6.3-astra-persistent": {
          "modelID": "gpt-6.3-astra",
          "name": "GPT-6.3 Astra Persistent · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "persistent", "reasoningSummary": "detailed" },
          "limit": { "context": 272000, "output": 65536 }
        },
        "gpt-6.2-astra": {
          "name": "GPT-6.2 Astra · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" },
          "limit": { "context": 272000, "output": 65536 },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } },
            { "id": "ultra", "settings": { "reasoningEffort": "ultra", "reasoningSummary": "detailed" } }
          ]
        },
        "gpt-6.2-sol": {
          "name": "GPT-6.2 Sol · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" },
          "limit": { "context": 500000, "output": 65536 },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } },
            { "id": "ultra", "settings": { "reasoningEffort": "ultra", "reasoningSummary": "detailed" } }
          ]
        },
        "gpt-6.1-sol": {
          "name": "GPT-6.1 Sol · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" },
          "limit": { "context": 500000, "output": 65536 },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } },
            { "id": "ultra", "settings": { "reasoningEffort": "ultra", "reasoningSummary": "detailed" } }
          ]
        },
        "gpt-6.1-terra": {
          "name": "GPT-6.1 Terra · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" },
          "limit": { "context": 500000, "output": 65536 },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } },
            { "id": "ultra", "settings": { "reasoningEffort": "ultra", "reasoningSummary": "detailed" } }
          ]
        },
        "gpt-6-sol": {
          "name": "GPT-6 Sol · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" },
          "limit": { "context": 272000, "output": 65536 },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } },
            { "id": "ultra", "settings": { "reasoningEffort": "ultra", "reasoningSummary": "detailed" } }
          ]
        },
        "gpt-6-luna": {
          "name": "GPT-6 Luna · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" },
          "limit": { "context": 272000, "output": 65536 },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ]
        },
        "gpt-6-astra": {
          "name": "GPT-6 Astra · codexLB",
          "capabilities": { "reasoning": { "supported": true } },
          "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" },
          "limit": { "context": 272000, "output": 65536 },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } },
            { "id": "ultra", "settings": { "reasoningEffort": "ultra", "reasoningSummary": "detailed" } }
          ]
        }
      }
    }
  },
  "model": "codexlb/gpt-6.3-astra"
}
```

Start OpenCode and select a model in `/models`, or test a single selection.

```sh
opencode run --model codexlb/gpt-6.3-astra "Reply with OK"
opencode run --model codexlb/gpt-6.3-astra-max "Reply with OK"
opencode run --model codexlb/gpt-6.3-astra-persistent "Reply with OK"
```

**Max** and **Persistent** are local [aliases](https://opencode.ai/docs/models/#aliases).
All three Astra 6.3 entries send `gpt-6.3-astra` to `/v1/responses`.
The default asks for `xhigh`. Max requests `max` without changing the service
tier. Persistent requests `persistent`, which codexLB-up 1.27.4 and later
translate to the Codex wire value `disabled`. A key policy may restrict or
override that choice. The alias alone cannot add Codex's long-running task
loop to OpenCode. For task continuation, see [Persistent in Codex](#ultra-and-persistent-on-gpt-63-astra).

## OpenClaw

In [OpenClaw 2026.12.13](https://github.com/openclaw/openclaw/releases/tag/v2026.12.13),
add a [custom provider](https://docs.openclaw.ai/gateway/config-tools/custom-providers)
to `~/.openclaw/openclaw.json`. Set `CODEX_LB_API_KEY` in the gateway's environment
or `~/.openclaw/.env`. For a local proxy with [API key auth](api-keys.md) disabled,
use `"apiKey": "dummy"`. The OpenClaw Responses client requires a nonempty key.

```jsonc
{
  "agents": {
    "defaults": {
      "model": { "primary": "codex-lb/gpt-6.3-astra" },
      "models": {
        "codex-lb/gpt-6.3-astra": { "params": { "cacheRetention": "short" } },
        "codex-lb/gpt-6.2-sol": { "params": { "cacheRetention": "short" } },
        "codex-lb/gpt-6.2-astra": { "params": { "cacheRetention": "short" } }
      }
    }
  },
  "models": {
    "mode": "merge",
    "providers": {
      "codex-lb": {
        "baseUrl": "http://127.0.0.1:2455/v1",
        "apiKey": "${CODEX_LB_API_KEY}",
        "api": "openai-responses",
        "models": [
          {
            "id": "gpt-6.3-astra",
            "name": "GPT-6.3 Astra (codex-lb)",
            "contextWindow": 272000,
            "input": ["text", "image"],
            "reasoning": true,
            "compat": { "supportedReasoningEfforts": ["low", "medium", "high", "xhigh", "max"] }
          },
          {
            "id": "gpt-6.2-sol",
            "name": "GPT-6.2 Sol (codex-lb)",
            "contextWindow": 500000,
            "input": ["text", "image"],
            "reasoning": true,
            "compat": { "supportedReasoningEfforts": ["low", "medium", "high", "xhigh", "max"] }
          },
          {
            "id": "gpt-6.2-astra",
            "name": "GPT-6.2 Astra (codex-lb)",
            "contextWindow": 272000,
            "input": ["text", "image"],
            "reasoning": true,
            "compat": { "supportedReasoningEfforts": ["low", "medium", "high", "xhigh", "max"] }
          }
        ]
      }
    }
  }
}
```

Check the configuration and the models OpenClaw can see.

```bash
openclaw config validate
openclaw models list --provider codex-lb
```

The `openai-responses` adapter sends requests to `POST /v1/responses`.
The declared [thinking levels](https://docs.openclaw.ai/tools/thinking#custom-openai-compatible-endpoints)
enable `/think xhigh` and `/think max`. OpenClaw handles `/think ultra` itself,
using the highest supported effort and adding planning and verification instructions.

## Hermes Agent

[Hermes Agent 1.0.4](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.4)
uses a [named provider](https://hermesagent.com/docs/integrations/providers#named-custom-providers)
in `~/.hermes/config.yaml`. Set `CODEX_LB_API_KEY` in the environment or
`~/.hermes/.env`. For a local proxy with API key auth disabled, omit `key_env`.

```yaml
providers:
  codex-lb:
    api: http://127.0.0.1:2455/v1
    key_env: CODEX_LB_API_KEY
    transport: codex_responses
    default_model: gpt-6.3-astra
    models:
      gpt-6.3-astra:
        context_length: 272000
        supports_vision: true
```

Use `codex_responses` to send requests to `POST /v1/responses` and replay
encrypted reasoning items on later turns. Older `custom_providers` lists
still work. Their `api_mode` field corresponds to `transport` above.

```bash
hermes chat --model custom:codex-lb:gpt-6.3-astra
```

To switch in an existing session, use the same provider and model.

```text
/model custom:codex-lb:gpt-6.3-astra
```

On this custom endpoint, Hermes sends `max` for its own `ultra` setting.
For Codex task delegation and continuation, see [Ultra and Persistent](#ultra-and-persistent-on-gpt-63-astra).

## OpenAI Python SDK

This example uses [openai-python 3.71.0](https://github.com/openai/openai-python/releases/tag/v3.71.0)
and the Responses API. Set `CODEX_LB_API_KEY` before starting Python.

```python
import os

from openai import OpenAI

client = OpenAI(
    base_url="http://127.0.0.1:2455/v1",
    api_key=os.environ["CODEX_LB_API_KEY"],
)

response = client.responses.create(
    model="gpt-6.3-astra",
    input="Reply with OK",
    reasoning={"effort": "high"},
)
print(response.output_text)
```

## Image generation and edits

Set `n` to the number of outputs you want. Both routes default to one image.

| Route | Request body | Non-streaming | `stream=true` |
| --- | --- | --- | --- |
| `POST /v1/images/generations` | JSON with `prompt` and optional `n` | 1 to 10 outputs | `n=1` only |
| `POST /v1/images/edits` | Multipart form with `prompt`, 1 to 16 `image` or `image[]` files, optional `mask` and optional `n` | 1 to 10 outputs | `n=1` only |

For example, send `{"model":"gpt-image-2","prompt":"A blue mug on a wooden table","n":3}`
to the generation route for three images. To get three edits of one photo, upload
the photo once and set the form field `n` to `3`. An invalid count returns HTTP 400.

The proxy checks quota and runs one operation at a time. It returns images
in order in `data` and sums the usage fields reported for every operation.
On failure, the batch stops and returns an error without partial results.
Reported usage still counts, including usage on failed or incomplete operations.
After detecting a disconnect, the proxy starts no further images.

For a batch subject to API key limits, the proxy must confirm each charge before
starting the next image. If the provider omits either input or output tokens,
the proxy counts any reported tokens and returns HTTP 503
(`usage_settlement_failed`) for an otherwise successful operation. An explicit
zero is valid. Check [key usage](api-keys.md#view-usage-by-period) before
retrying a batch. Repeating earlier operations consumes quota again.

See the [Images API specification](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/images-api-compat).

---

*Specs: [responses-api-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/responses-api-compat) · [images-api-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/images-api-compat) · [chat-completions-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/chat-completions-compat) · [realtime-api-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/realtime-api-compat) · [proxy-admission-control](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/proxy-admission-control) · [proxy-warmup](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/proxy-warmup) · [files-upload-protocol](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/files-upload-protocol) · [audio-transcriptions-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/audio-transcriptions-compat) · [model-catalog-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/model-catalog-compat) · [runtime-portability](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/runtime-portability)*
