# Context: user-documentation

Normative requirements live in [`spec.md`](./spec.md). This document carries the
rationale and operational notes for the docs site and entry-point documents.

## Purpose

Restore the founding "1-click setup" promise of the entry-point documents. The
README had grown to 653 lines and `.env.example` to 115 lines / ~45 active
values; both buried the quickstart. Detailed material now has a real home (the
published mkdocs-material site at https://lok3rn3t.github.io/codexLB-up/) so the
README and sample env stay slim without losing content.

## Decisions

- **mkdocs-material, docs at `docs/` root.** `docs_dir: docs` means the
  existing `docs/screenshots/` images ship into the site unchanged and README
  image paths keep working on GitHub. Pages live directly under `docs/` (not
  `docs/content/`) so the site homepage is
  `https://lok3rn3t.github.io/codexLB-up/` itself.
- **Strict build as the docs gate.** The `validation:` block in `mkdocs.yml`
  plus `--strict` turns broken internal links, missing anchors, and
  nav-orphaned pages into CI failures. Corollary: any stray `.md` dropped into
  `docs/` breaks the build — keep scratch notes out.
- **`--only-group docs`** keeps the docs build from installing the app
  dependency tree; `uv run --no-sync` stops the run step from re-syncing to the
  dev defaults. The `docs` group is not in uv default-groups, so `make test`
  and friends do not pull mkdocs.
- **Deploy only from `codexLB-up`, never cancel in-flight.** PR runs stop after the
  strict build; push runs upload the Pages artifact and deploy via
  `actions/deploy-pages` (`build_type=workflow`).
- **README keeps exactly one client path inline** (Codex CLI `config.toml`) —
  the most common client — with a table linking the rest. No badges; a single
  prominent documentation link line instead (locked decision).
- **all-contributors block stays in README.md** between its markers; the
  generated table is bot-managed and is not hand-written complexity.
- **`.env.example` drift values were deleted, not corrected.** The sample is
  all-commented so it can never drift into behavior changes again. The
  commented `# CODEX_LB_LEADER_ELECTION_ENABLED=false` escape hatch is pinned
  by `tests/unit/test_helm_replica_artifacts.py`.
- **OpenSpec stays normative.** Docs pages carry footer links to their
  governing capability; they render behavior, they do not define it.
- **Community companions stay separate.** Small operator tools that consume an
  existing API can be maintained in independent repositories and linked from
  the docs once they are public and tested. A listing keeps the tool
  discoverable without adding its runtime, CI, release process, or support
  surface to codex-lb. The first listings cover the independently published
  [Codex LB Status Bar](https://github.com/sm1ee/codex-lb-statusbar) and the
  read-only
  [codex-lb SwiftBar](https://github.com/joschi655/codex-lb-swiftbar),
  following the maintainer direction in
  [PR #1233](https://github.com/Soju06/codex-lb/pull/1233#issuecomment-4988227303).
  Listings also carry least-privilege guidance: guest access for monitoring
  where the companion supports it, and admin access only for control features;
  each companion remains responsible for documenting its current auth modes.
  [Codex LB for Omarchy](https://github.com/janaki-sasidhar/omarchy-codex-lb) extends this pattern to Linux with a native Omarchy Quattro plugin using the same dashboard API. Its monitoring-only scope includes guest access, account quota and usage summaries, reset timing, and optional desktop notifications.
  [Codex-LB Rates](https://github.com/uniskela/codex-lb-rates) extends this pattern to Home Assistant with pool and per-account remaining-% sensors via the same dashboard API, supporting guest and admin login for monitoring.
  Placement: the listing renders as an appendix-level section at the end of
  `docs/index.md` (below core usage and screenshots) and is kept
  self-contained so it can move to a dedicated page once the list grows; a
  short mirror lives in the README under the Documentation section (a
  sub-heading, not a new top-level README section, per the simplicity
  budgets).
- **zh-CN README gets a canonical-English banner** rather than a parallel diet;
  full i18n (mkdocs-static-i18n) is a deferred follow-up.

## Constraints / failure modes

- GitHub Pages must be enabled out-of-band by an admin
  (`gh api -X POST repos/Lok3rn3t/codexLB-up/pages -f build_type=workflow`) before
  the first `codexLB-up` deploy; until then the deploy job fails while the build
  check still protects PRs.
- `uv.lock` must be regenerated whenever the `docs` group changes — CI and the
  Makefile use `--frozen` unconditionally.
- PyPI reads `docs/distribution.md`. Use absolute links there so the same guide
  works both in package metadata and on the site.

## OpenCode reasoning choices

[OpenCode 2.6.4](https://github.com/anomalyco/opencode/blob/v2.6.4/packages/core/src/plugin/provider/openai.ts#L249-L369)
checks both the provider ID `openai` and the variant ID `persistent`. The old
custom provider only sent the effort. With the native provider,
`openai/gpt-6.3-astra-persistent#persistent` sends the bare model ID
`gpt-6.3-astra`, effort `disabled`, session instructions, a deadline and time
reminders. The client manages these instructions. The proxy applies its
[reasoning policy](../responses-api-compat/spec.md) to the request.

The `LB` suffix distinguishes the configured models from other entries in
the built-in catalog. For example, **GPT-6.3 Astra LB** still sends
`gpt-6.3-astra`. The example leaves transport selection to the provider.
In loopback tests, OpenCode 2.6.4 used WebSocket on `/v1/responses` and
retried over HTTP when the server rejected the upgrade with status 426.

The two entries let OpenCode remember different variants. During a loopback
test, switching only the variant in a running chat updated the instructions
but left the old effort in subsequent requests. Switching entries via
`/models` changed both and sent a cancellation when leaving Persistent.
A new chat also picked up the selected effort.

OpenCode 2.6.4 merges variants by ID. Its built-in variants used automatic
summaries even when the base model requested detailed summaries. The
explicit variants keep the detailed setting for all five fixed efforts.
For example, `openai/gpt-6.3-astra#low` requests `low` with a detailed
summary. Other built-in choices remain available. The Persistent profile
keeps its automatic summary.

A saved OpenAI credential took precedence over the environment in a test
with synthetic keys. The guide uses separate XDG directories and
`--standalone` to keep the provider override, credentials and picker state
apart from the regular client. In this setup, only `CODEX_LB_API_KEY`
reached the loopback server, even with `OPENAI_API_KEY` set. An inherited
catalog entry does not imply that the proxy key can use that model.

## Client authentication and model discovery

The signed-in Codex example uses the `codex-lb` provider named `openai`.
It selects `gpt-6-astra` with `xhigh` effort and requests the proxy's native
catalog at `/backend-api/codex/models`. Selecting a model alone does not
refresh the picker. Place the model settings before `[features]` and merge
the discovery flag into any existing features table.

With `requires_openai_auth = true`, Codex can send a saved OpenAI credential
to the provider, so the quick start targets a trusted loopback proxy. The
[protected configuration](../../../docs/client-setup.md#with-api-key-auth)
uses only `CODEX_LB_API_KEY` and disables OpenAI authentication. Both URLs
use the same origin. For an anonymous connection, omit the explicit catalog
URL as well as the key to avoid an empty picker in clients that require
credentials for discovery. The separate named profile keeps its own proxy
key and capability header. See the [provider authentication guide](https://learn.chatgpt.com/docs/auth#alternative-model-providers).

In a loopback test with synthetic credentials, the Codex CLI 0.179.0 app
server loaded all 12 fixture models from the quick start, the download and
the protected configuration. The first two sent the saved credential to
the catalog endpoint. The protected provider sent only the proxy key.

Model discovery and remote compaction use separate settings. In a manual
compaction test with Codex CLI 0.179.0, the lowercase provider sent an
ordinary summarization request by default. Adding
`capabilities.remote_compaction = "v2"` to that provider made the last
input item a `compaction_trigger` on the Responses WebSocket. Keep this
[protocol choice](../responses-api-compat/spec.md#requirement-codex-compaction-triggers-are-bridged-into-compact-output)
optional and independent of the model picker.

The [client guide](../../../docs/client-setup.md) also covers OpenCode 2.6.4,
OpenClaw 2026.12.13, Hermes Agent 1.0.5 and openai-python 3.74.1. Local tests
used synthetic keys and simulated model replies. OpenClaw and Hermes map
their Ultra setting to `max` on these custom endpoints. A named Hermes
provider needs an explicit default in a new profile. Omitting its key can
select a different credential when the configured API base URLs match.

## Example

A user asks "how do I upgrade the compose Postgres volume?" — the README
Configuration section links the docs Database page;
`https://lok3rn3t.github.io/codexLB-up/database/` carries the verbatim 16→18
runbook and links the `database-backends` / `database-migrations` specs for the
normative behavior.
