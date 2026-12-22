# Client Setup

The examples use a proxy on the same machine. For a remote proxy, replace
the loopback address with a trusted HTTPS endpoint or use a secure tunnel.
If [API key auth](api-keys.md) is enabled, set `CODEX_LB_API_KEY` to a key
from the dashboard in the environment that starts the client. Keep real keys
out of configuration files and shell history.

Model availability is discovered from the upstream Codex model catalog and can vary by account plan, workspace, rollout, and upstream deprecation state. Prefer the live `GET /v1/models` or `GET /backend-api/codex/models` response over a copied static table when configuring clients or API-key model allowlists.

The [Images API](#image-generation-and-edits) can serve `gpt-image-*` models
even when the catalog omits them. See the
[Images API example and troubleshooting notes](https://github.com/Lok3rn3t/codexLB-up/blob/f10cdd7b8cdef6a55fdd3a30ccd4d8b19fa15561/openspec/specs/images-api-compat/context.md#model-discovery-and-direct-api-example).

The examples use GPT-6 Astra, GPT-6.3 Astra and other models from the fork's bundled
catalog. For example, `gpt-6.3-astra` and `gpt-6.2-astra` default to 272,000
input tokens. `gpt-6.2-sol` and `gpt-6.1-terra` default to 500,000. Check the
[live context window](#opting-into-the-872k-context-window) before raising a limit.

| Client | Endpoint | Config |
|--------|----------|--------|
| [Codex CLI](#codex-cli-ide-extension) | `http://127.0.0.1:2455/backend-api/codex` | `~/.codex/config.toml` |
| [OpenCode](#opencode) | `http://127.0.0.1:2455/v1` | `~/.codexlb/config/opencode/opencode.json` |
| [OpenClaw](#openclaw) | `http://127.0.0.1:2455/v1` | `~/.openclaw/openclaw.json` |
| [Hermes Agent](#hermes-agent) | `http://127.0.0.1:2455/v1` | `~/.hermes/config.yaml` |
| [OpenAI Python SDK](#openai-python-sdk) | `http://127.0.0.1:2455/v1` | Code |
| [OpenWhispr and speech clients](#audio-transcription) | `http://127.0.0.1:2455/v1` | Model `gpt-4o-transcribe` |

## Codex CLI / IDE Extension

To use OpenAI sign-in with a trusted local proxy, add these settings to
`~/.codex/config.toml`. Codex can send your saved OpenAI credential to the
proxy. If the proxy requires its own key, use the
[API key configuration](#with-api-key-auth).

```toml
model = "gpt-6-astra"
model_reasoning_effort = "xhigh"
model_provider = "codex-lb"

[features]
api_key_model_discovery = true

[model_providers.codex-lb]
name = "openai"
base_url = "http://127.0.0.1:2455/backend-api/codex"
model_catalog_url = "http://127.0.0.1:2455/backend-api/codex/models"
wire_api = "responses"
supports_websockets = true
supports_standalone_web_search = true # requires codex-lb >= 1.22.0
requires_openai_auth = true # Use OpenAI sign-in with the Codex app
```

Keep the three model settings above the first table. If `[features]` or
`[model_providers.codex-lb]` already exists, update its entries in place.
Use lowercase `openai` for the provider name, as shown in the
[downloadable configuration](examples/codex/config.toml). Quit and reopen
Codex to refresh the model picker.

The picker reads the native catalog from `model_catalog_url`. Keep both URLs
on the same origin (scheme, host and port). For a remote proxy, use HTTPS
and the [proxy key](#with-api-key-auth) for both requests. For anonymous
local access, set `requires_openai_auth = false` and omit `model_catalog_url`
and `env_key`. See [provider authentication](https://learn.chatgpt.com/docs/auth#alternative-model-providers).

**Optional remote compaction.** With `name = "openai"`, Codex CLI 0.179.0
[defaults to local compaction](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/model-provider/src/capabilities.rs#L45-L65).
To request remote context compaction, add `capabilities.remote_compaction = "v2"`
inside `[model_providers.codex-lb]`. [Protocol v2](https://github.com/openai/codex/blob/rust-v0.179.0/codex-rs/model-provider-info/src/capabilities.rs#L27-L35)
sends a `compaction_trigger` through the existing Responses endpoint.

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
above `[features]` and all other tables in your Codex configuration. Optional `service_tier = "fast"`
requests priority processing independently of the effort. [GPT-6.3 Astra](https://developers.openai.com/api/docs/models/gpt-6.3-astra)
supports Fast. Check the current catalog for [Ultrafast eligibility](https://learn.chatgpt.com/docs/agent-configuration/speed).
The service tier returned by the provider can differ from the one requested.

| Client choice | Typical Astra request | Meaning |
| --- | --- | --- |
| `xhigh` or `max` | The selected effort | Fixed reasoning depth |
| `ultra` | `xhigh` with proactive delegation instructions | Codex can delegate work when appropriate |
| `persistent` | `disabled` with long-running instructions | Codex manages time and continuation |

In [Codex](https://developers.openai.com/codex/models/), the client
[resolves the effort](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/protocol/src/openai_models/reasoning_effort.rs#L8-L38)
and [controls delegation](https://github.com/openai/codex/blob/rust-v0.178.0/codex-rs/core/src/session/multi_agents.rs#L122-L123). A proxy override alone cannot launch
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
name = "openai"
base_url = "http://127.0.0.1:2455/backend-api/codex"
wire_api = "responses"
env_key = "CODEX_LB_API_KEY"
supports_websockets = true
requires_openai_auth = false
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
: "${CODEX_LB_API_KEY:?Set CODEX_LB_API_KEY before starting Codex}"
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

The Daybreak example uses only the proxy key. It does not enable Codex's
built-in `$imagegen` tool. Images HTTP routes reject the Daybreak header
before selecting an account. Keep the header for restricted tasks. See the
[Images compatibility context](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/images-api-compat/context.md#codex-provider-eligibility).

### WebSocket transport

Optional: pin native upstream WebSockets for Codex streaming while keeping `codex-lb` pooling.
The upstream stream transport is a dashboard setting: Settings → Routing → Upstream stream
transport (`auto`, `http`, or `websocket`). It applies without a restart and is the only place
this value is configured; there is no environment variable for it.

`auto` is the default and uses native WebSockets for native Codex headers or models that prefer them.

On Auto, compatible clients can send a large turn over HTTP before uploading
an oversized WebSocket message. See [Large Codex requests](routing.md#large-codex-requests)
for screenshot handling, HTTP 413 errors and reverse proxy checks.

If Codex reconnects after a rate limit, keep the same thread and key.
[Quota recovery](routing.md#codex-quota-recovery) explains when a complete
conversation can move to another account. For `error decoding response body`,
use the [stream diagnostics](routing.md#interrupted-codex-http-streams) to
locate the interruption before resubmitting a tool action.

If the [HTTP bridge refuses a retry](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/responses-api-compat/context.md#retry-refusals-in-native-codex-streams)
during cooldown or after another turn has claimed recovery, respect the HTTP 503
`Retry-After` delay in seconds. After the stream starts, the proxy can send
that delay in `response.error.headers["Retry-After"]` on `response.failed`
and an SSE `retry` value in milliseconds. Check whether the
original turn completed before resubmitting work with side effects.

Note: Codex itself does not currently expose a stable documented
`wire_api = "websocket"` or WebSocket-only provider mode.
`supports_websockets = true` enables WebSocket attempts but does not disable
HTTP fallback. Removed `responses_websockets` feature flags are not a
fail-closed transport control.

For a container that can only reach the internet through an outbound proxy,
set `WSS_PROXY` alongside `HTTPS_PROXY` in the codex-lb environment. For
example, both can point to `http://proxy:3128`. An HTTP Responses stream
can open a secure upstream WebSocket. The aiohttp path looks up the proxy
for the `wss` scheme and can attempt direct DNS resolution if that setting
is missing. Keep lowercase variants consistent when both are present.
See [outbound HTTP clients](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/outbound-http-clients).

Direct upstream websocket handshakes automatically honor standard proxy environment variables when they are
present. `wss://` handshakes check `wss_proxy`, `socks_proxy`, `https_proxy`, and `all_proxy`;
plain `ws://` handshakes also check `ws_proxy` and `http_proxy`. Set
`CODEX_LB_UPSTREAM_WEBSOCKET_TRUST_ENV=false` only when websocket handshakes must bypass those
environment proxies and connect directly.

### With API key auth

When [API key auth](api-keys.md) is enabled, set `CODEX_LB_API_KEY` in the
environment of the process starting Codex. Keep the model settings and
`[features]` from the [first example](#codex-cli-ide-extension). Replace
its provider table with the following one so Codex uses the proxy key for
both the catalog and Responses requests.

```toml
[model_providers.codex-lb]
name = "openai"
base_url = "http://127.0.0.1:2455/backend-api/codex"
model_catalog_url = "http://127.0.0.1:2455/backend-api/codex/models"
wire_api = "responses"
env_key = "CODEX_LB_API_KEY"
requires_openai_auth = false
supports_websockets = true
supports_standalone_web_search = true # requires codex-lb >= 1.22.0
```

```bash
: "${CODEX_LB_API_KEY:?Set CODEX_LB_API_KEY before starting Codex}"
codex
```

### Verify WebSocket transport

Log only the WebSocket handshake for one run. This uses model quota.

```bash
RUST_LOG=codex_api::endpoint::responses_websocket=info codex exec "Reply with OK only."
```

Healthy websocket signals:

- Codex CLI 0.178.0 logs show `connecting to Responses WebSocket` and
  `successfully connected to Responses WebSocket status=101`
- `codex-lb` logs show `WebSocket /backend-api/codex/responses`
- `codex-lb` logs do **not** show fallback `POST /backend-api/codex/responses` for the same run

If you run `codex-lb` behind a reverse proxy, make sure it forwards WebSocket upgrades — see [Remote Access](deployment/remote.md).

### Migrating from direct OpenAI (session retagging)

Codex CLI 0.178.0 lists sessions across providers. Try `codex resume --all`
to include other working directories, or `codex resume <SESSION_ID>` to
open a specific session. Use `--include-non-interactive` for scripted runs.

Retagging rewrites local session metadata. Use it only for clients or
workflows that still filter by provider. Review the dry run and the
[backup and rollback instructions](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/runtime-portability/context.md#codex-session-retagging)
before applying changes.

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

[Download opencode.json](examples/opencode.json) for
[OpenCode 2.6.4](https://github.com/anomalyco/opencode/releases/tag/v2.6.4).
The built-in `openai` provider sends requests to `/v1/responses`. OpenCode
chooses the transport. Version 2.6.4 tries WebSocket first and falls back
to HTTP if the server returns `426 Upgrade Required`. The `LB` suffix
identifies the configured entries in `/models` without changing model IDs.

If you used the old `codexlb/*` example, select the new entries in
`/models`. OpenCode checks the provider ID and the selected variant when it
activates Persistent.

!!! warning "Keep your direct OpenAI login separate"
    This configuration sends **all** `openai/*` requests to codexLB. A saved
    OpenAI or ChatGPT credential can take priority over `CODEX_LB_API_KEY`.
    Use a separate configuration and data directory for the proxy. Keep
    direct OpenAI sign-ins in your usual profile.

### Start a separate OpenCode profile

Save the download as `~/.codexlb/config/opencode/opencode.json`. For a remote
proxy, set `baseURL` to its trusted HTTPS endpoint ending in `/v1`. Open a
fresh terminal and set `CODEX_LB_API_KEY` there if the proxy requires a key.
Run the commands below in that terminal. Close it to return to your usual
environment.

=== "PowerShell"

    ```powershell
    $env:XDG_CONFIG_HOME = "$HOME/.codexlb/config"
    $env:XDG_DATA_HOME = "$HOME/.codexlb/data"
    $env:XDG_STATE_HOME = "$HOME/.codexlb/state"
    opencode --standalone
    ```

=== "Bash / Zsh"

    ```sh
    export XDG_CONFIG_HOME="$HOME/.codexlb/config"
    export XDG_DATA_HOME="$HOME/.codexlb/data"
    export XDG_STATE_HOME="$HOME/.codexlb/state"
    opencode --standalone
    ```

`--standalone` starts a private server for this invocation. The separate
state directory keeps model preferences apart. If another file overrides
the endpoint, check project settings and `OPENCODE_CONFIG` with
`opencode debug config --standalone`. Keep that output private.

### Choose a model in `/models`

For each of the eight base models, choose `low`, `medium`, `high`, `xhigh`
or `max` in `/variants` to set the reasoning effort and request a detailed
summary. Choose `Default` to use the model's configured effort.

OpenCode also keeps built-in variants such as `none` on some models and
`persistent` on GPT-6.3 Astra. Use the separate Persistent entry below to
keep its selection independent. Both Astra entries send `gpt-6.3-astra`.

| Entry under codexLB | Select on first use | What OpenCode sends |
| --- | --- | --- |
| GPT-6.3 Astra LB | `xhigh` or `Default` | `xhigh` by default |
| GPT-6.3 Astra LB | `max` | Fixed effort `max` |
| GPT-6.3 Astra Persistent LB | `persistent` | Effort `disabled` plus session instructions, a deadline and time reminders |

For **GPT-6.3 Astra Persistent LB**, change the initial selection from
`Default` to **`persistent`**. Check for **· persistent** at the end of the
line below the prompt. OpenCode remembers the variant for each entry.
A restricted proxy key must
[allow Persistent](api-keys.md#reasoning-effort-policies).

To switch between ordinary and Persistent work in an existing chat, use
`/models` to switch entries. In OpenCode 2.6.4, changing only `/variants`
can update the session instructions while requests keep the previous effort.
Use `/new` after a variant change to start a fresh chat with that effort.

[OpenCode's Persistent mode](https://github.com/anomalyco/opencode/blob/v2.6.4/packages/core/src/plugin/provider/openai.ts#L249-L369)
sets a 24-hour deadline in instructions. A task can finish earlier. To see
reasoning summaries when the server provides them, open `/settings` → **Session**
and set **Thinking** to **show** and **Verbosity** to **medium**.
These options only control what the chat displays.

### Run from the command line

Use the same terminal with the directories set above. Include the variant
after `#` to make the selection explicit.

```sh
opencode run --standalone --model "openai/gpt-6.3-astra#xhigh" "Reply with OK"
opencode run --standalone --model "openai/gpt-6.3-astra#max" "Reply with OK"
opencode run --standalone --model "openai/gpt-6.3-astra-persistent#persistent" "Reply with OK"
```

The picker also lists other built-in models. Check `GET /v1/models` on your
proxy for the models your key can use. The output limits below are client
settings.

### Example configuration

```json
{
  "$schema": "https://opencode.ai/config.json",
  "model": "openai/gpt-6.3-astra",
  "providers": {
    "openai": {
      "name": "codexLB",
      "env": ["CODEX_LB_API_KEY"],
      "settings": {
        "baseURL": "http://127.0.0.1:2455/v1"
      },
      "models": {
        "gpt-6.3-astra": {
          "name": "GPT-6.3 Astra LB",
          "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ],
          "limit": { "context": 272000, "output": 65536 }
        },
        "gpt-6.3-astra-persistent": {
          "modelID": "gpt-6.3-astra",
          "name": "GPT-6.3 Astra Persistent LB",
          "capabilities": { "reasoning": { "supported": true } },
          "variants": [
            {
              "id": "persistent",
              "settings": {
                "reasoningEffort": "disabled",
                "reasoningSummary": "auto",
                "include": ["reasoning.encrypted_content"]
              }
            }
          ],
          "limit": { "context": 272000, "output": 65536 }
        },
        "gpt-6.2-astra": {
          "name": "GPT-6.2 Astra LB",
          "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ],
          "limit": { "context": 272000, "output": 65536 }
        },
        "gpt-6.2-sol": {
          "name": "GPT-6.2 Sol LB",
          "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ],
          "limit": { "context": 500000, "output": 65536 }
        },
        "gpt-6.1-sol": {
          "name": "GPT-6.1 Sol LB",
          "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ],
          "limit": { "context": 500000, "output": 65536 }
        },
        "gpt-6.1-terra": {
          "name": "GPT-6.1 Terra LB",
          "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ],
          "limit": { "context": 500000, "output": 65536 }
        },
        "gpt-6-sol": {
          "name": "GPT-6 Sol LB",
          "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ],
          "limit": { "context": 272000, "output": 65536 }
        },
        "gpt-6-luna": {
          "name": "GPT-6 Luna LB",
          "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ],
          "limit": { "context": 272000, "output": 65536 }
        },
        "gpt-6-astra": {
          "name": "GPT-6 Astra LB",
          "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" },
          "variants": [
            { "id": "low", "settings": { "reasoningEffort": "low", "reasoningSummary": "detailed" } },
            { "id": "medium", "settings": { "reasoningEffort": "medium", "reasoningSummary": "detailed" } },
            { "id": "high", "settings": { "reasoningEffort": "high", "reasoningSummary": "detailed" } },
            { "id": "xhigh", "settings": { "reasoningEffort": "xhigh", "reasoningSummary": "detailed" } },
            { "id": "max", "settings": { "reasoningEffort": "max", "reasoningSummary": "detailed" } }
          ],
          "limit": { "context": 272000, "output": 65536 }
        }
      }
    }
  }
}
```

## OpenClaw

In [OpenClaw 2026.12.13](https://github.com/openclaw/openclaw/releases/tag/v2026.12.13),
add a [custom provider](https://docs.openclaw.ai/gateway/config-tools/custom-providers)
to `~/.openclaw/openclaw.json`. Set `CODEX_LB_API_KEY` in the gateway's environment
or `~/.openclaw/.env`. For a loopback proxy with [API key auth](api-keys.md)
disabled, remove the `apiKey` line. Merge the entries with any existing providers
and model allowlist.

```jsonc
{
  "agents": {
    "defaults": {
      "model": { "primary": "codex-lb/gpt-6.3-astra" },
      "models": {
        "codex-lb/gpt-6.3-astra": {},
        "codex-lb/gpt-6.2-sol": {},
        "codex-lb/gpt-6.2-astra": {}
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

The model list shows the configured inventory. To test the full request path,
run the following command. It consumes model quota.

```bash
openclaw agent exec "Reply only with OK." --model codex-lb/gpt-6.3-astra --thinking max --timeout 30 --json
```

The `openai-responses` adapter sends requests to `POST /v1/responses`.
The declared [thinking levels](https://docs.openclaw.ai/tools/thinking#custom-openai-compatible-endpoints)
enable `/think xhigh` and `/think max`. OpenClaw 2026.12.13 handles Ultra
locally and sends `max` with these models. Persistent is unavailable on this route.

## Hermes Agent

[Hermes Agent 1.0.5](https://github.com/NousResearch/hermes-agent/releases/tag/v1.0.5)
uses a [named provider](https://hermesagent.com/docs/integrations/providers#named-custom-providers)
in `~/.hermes/config.yaml`. Set `CODEX_LB_API_KEY` in the environment or
`~/.hermes/.env`. For a loopback proxy with authentication disabled,
replace `key_env: CODEX_LB_API_KEY` with `api_key: local`. This prevents
fallback to `OPENAI_API_KEY` if the base URLs match.

For a fresh profile, include the top-level `model` section so Hermes selects
the custom provider at startup. To keep an existing default, merge just the
`providers.codex-lb` section and select the model explicitly.

```yaml
model:
  provider: custom:codex-lb
  default: gpt-6.3-astra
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
hermes chat --model custom:codex-lb:gpt-6.3-astra -q "Reply with OK" --oneshot
```

To switch in an existing session, use the same provider and model.

```text
/model custom:codex-lb:gpt-6.3-astra
```

On this custom endpoint, Hermes sends `max` for its own `ultra` setting.
For Codex task delegation and continuation, see [Ultra and Persistent](#ultra-and-persistent-on-gpt-63-astra).

## OpenAI Python SDK

This example uses [openai-python 3.74.1](https://github.com/openai/openai-python/releases/tag/v3.74.1)
and the Responses API. In a dedicated Python environment, run
`python -m pip install "openai==3.74.1"`. Set `CODEX_LB_API_KEY` before
starting Python. For a loopback proxy with authentication disabled,
replace the `api_key` argument with `api_key="local"`.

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

## Audio transcription

In OpenWhispr or another OpenAI-compatible speech client, set the base URL
to `http://127.0.0.1:2455/v1` and select `gpt-4o-transcribe`. Clients that
ask for a full upload URL use `http://127.0.0.1:2455/v1/audio/transcriptions`.
Send the `model` and audio `file` as multipart form fields.

To check discovery without uploading audio, request
`GET /v1/models/gpt-4o-transcribe` with the same key. The built-in entry
reports `api_types: ["audio_transcriptions"]`. A visible registry or Model
Source entry with the same ID keeps its metadata. Discovery checks local
configuration and stored account status without contacting the provider.

If the lookup returns `404 model_not_found`, check the key's allowed and
enforced models. For subscription access, the key needs at least one active
Codex OAuth account in its scope. If you use an external provider instead,
explicitly assign the key to an enabled Model Source that supports audio
transcription and has `gpt-4o-transcribe` enabled.

The subscription route accepts `gpt-4o-transcribe`. A different ID such as
`gpt-transcribe` requires a separately configured audio Model Source.
See [subscription transcription discovery](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/model-catalog-compat/context.md#subscription-transcription-discovery).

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

*Specs: [user-documentation](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/user-documentation) · [responses-api-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/responses-api-compat) · [images-api-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/images-api-compat) · [chat-completions-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/chat-completions-compat) · [realtime-api-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/realtime-api-compat) · [proxy-admission-control](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/proxy-admission-control) · [proxy-warmup](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/proxy-warmup) · [files-upload-protocol](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/files-upload-protocol) · [audio-transcriptions-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/audio-transcriptions-compat) · [model-catalog-compat](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/model-catalog-compat) · [runtime-portability](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/runtime-portability)*
