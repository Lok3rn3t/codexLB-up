# Mode resolution and verification

## Client evidence

The reference client is [Codex CLI 0.177.4](https://github.com/openai/codex/releases/tag/rust-v0.177.4).
The [effort resolver](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/protocol/src/openai_models/reasoning_effort.rs),
[session tests](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/core/tests/suite/reasoning_effort_override.rs) and
[agent configuration](https://github.com/openai/codex/blob/rust-v0.177.4/codex-rs/core/src/session/multi_agents.rs) explain why two
different client choices can produce the same wire effort.

Six CLI runs targeted a local codexLB-up instance backed by a simulated Responses
service. The proxy's bundled catalog covered xhigh, max, Ultra and Persistent.
The official Codex catalog supplied two additional controls for Ultra and Persistent.
Both catalogs resolved Astra Ultra to `xhigh` with proactive delegation instructions
and Persistent to `disabled` with time-budget instructions. Fixed xhigh and max
remained distinct and unlabeled. Every run requested `fast` and the receiver saw
`priority`. This verifies request shaping and logging. It cannot establish a
production account's actual tier, task length or decision to delegate.

## WebSocket controls

A second set of six CLI calls used direct WebSockets with the same two catalogs.
Two further runs selected Ultra and Persistent without a pinned catalog. Each
warm-up frame had `generate: false`. The Astra Ultra warm-up carried `xhigh`
without the delegation marker. The following generation frame supplied it.
Simulated responses returned `default` independently of the requested `priority`.

Twelve more CLI calls compared the bundled catalog with a synthetic catalog that
also advertised Ultrafast. Codex omitted an unsupported tier and sent `ultrafast`
when the catalog enabled it. The Fast and Ultrafast switches independently removed
only their respective tiers. None of these tests changed an account's capabilities.

## Compatibility decisions

- The public Responses deadline format is preserved independently of Codex's mode sentinel.
- Private per-request state protects client choices during repeated normalization.
  Configuration updates are applied in input order. Direct WebSocket continuations
  reuse state only for a matching predecessor, model and pinned effort.
- A Codex developer marker can identify Ultra for display. Text never authorizes a request.
  A verified owner hop can lose a mode label when only a fixed effort remains observable.
- A source that supplies no levels retains the historical max fallback. With known
  levels we exclude both modes from fixed candidates to avoid forwarding a mode name
  as an effort on unusual third-party catalogs.
- The migration adds one optional column. Existing usage, cost and speed data stay intact.

See the [request contract](../../../specs/responses-api-compat/context.md#codex-reasoning-modes),
[operator instructions](../../../../docs/client-setup.md#ultra-and-persistent-on-gpt-63-astra)
and [dashboard comparison](screenshots/modes-after.jpg). All screenshots use synthetic requests.
