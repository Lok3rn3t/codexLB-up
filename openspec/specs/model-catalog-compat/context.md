# Model catalog compatibility context

See the [catalog specification](spec.md) for the normative contracts.

## Temporary quota limits

Refreshing a plan requires an active account. Another plan's successful refresh preserves existing mappings for accounts that are rate-limited or out of quota. For example, when only the Team account is limited, a Pro refresh no longer removes evidence for Team models. The selector still checks current account eligibility. If no account can fetch, the leader consults the persisted snapshot and lets it expire normally. A successful refresh excludes paused accounts and accounts that need reauthentication.

## Subscription transcription discovery

Speech clients such as OpenWhispr can check a model ID before uploading
audio. A 404 from `GET /v1/models/gpt-4o-transcribe` stopped that flow even
when `POST /v1/audio/transcriptions` could accept the request.

The OpenAI-compatible catalog supplies a fallback entry with
`api_types: ["audio_transcriptions"]` independently of the generation
registry. The built-in route requires model access and an active Codex
OAuth account. A subscription key scoped only to paused accounts receives a 404 even
when another account in the pool is active. The check reads stored account
status and assignments. An existing eligible registry or Model Source entry
keeps its metadata.

When a key explicitly selects an enabled audio source serving this same ID,
the upload route can use that source without OAuth. Discovery uses the same
source selection rules to keep that entry visible. An unassigned source or
a source without audio support cannot enable subscription discovery.

Discovery does not change audio routing, grant access to an account, or
add a generation model to the Codex picker.

## Cold-start discovery

The metadata updater reads `codex-rs/models-manager/models.json` from the stable OpenAI Codex release. The generated snapshot records its source tag. It supplies public shell-model capabilities and plan lists before account discovery, including models added in newer releases. The compatibility entries for pinned older clients take precedence for overlapping IDs. The proxy obtains prompt templates and account entitlements through live discovery. The separate price catalog can include historical and API-only models.

## Source base instructions

An OpenAI-compatible source can supply `base_instructions` in each model's
`raw_metadata_json`. The registry projects a string value into its first-class
instruction field so both Codex catalog routes return it unchanged. Other
JSON types retain the existing empty default.

For example, `{"base_instructions": "Keep the project's existing coding style."}`
returns that sentence in the source model's Codex catalog entry. The projection
preserves whitespace and Unicode; it does not choose or rewrite the source's
instructions.

Importing only a model slug and context window cannot restore metadata that was
never stored. Keep the source's instruction and capability fields when importing
models. Clients with a pinned `model_catalog_json` file need to refresh that file
to receive catalog changes. Instruction projection does not infer namespace,
WebSocket or Responses Lite support; those retain their existing contracts.

## Codex reasoning metadata

The bundled [Codex 0.177.4 catalog](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/models-manager/models.json)
preserves `multi_agent_reasoning_effort` and advertised modes. For a public model
that lists Persistent, the generator also copies `persistent_instructions` and
`persistent_turn_budget` from the model's messages. Other prompt templates and
persona fields remain excluded from the generated snapshot. Live discovery
supplies account-specific capabilities and instructions.

For GPT-6.3 Astra the published multi-agent effort is `xhigh`. The Persistent
budget is 86,400 seconds with a 43,200-second refresh interval. Clients can end
earlier and actual access depends on the account. The catalog advertises clock
support. A client need not send a top-level clock tool on every Codex request.

See [mode resolution](../responses-api-compat/context.md#codex-reasoning-modes)
and [client activation](../../../docs/client-setup.md#ultra-and-persistent-on-gpt-63-astra).

## Exact model lookup

Clients can verify an ID before starting inference. A single-model lookup uses the public list projection, including key and source restrictions. For example, a key that can list `team/model-a` can fetch `/v1/models/team/model-a`. A hidden or unknown ID gives the same error. A client version only switches the list route to the Codex envelope. The public item uses the upstream creation timestamp or zero when it is unavailable, so adjacent reads agree.

Codex shell-command entries may be usable despite the upstream public API flag. Explicitly selecting a slug on a key makes that entry discoverable by that key. Unrestricted catalogs and automation defaults do not include these entries. Account eligibility is still checked at inference time.
