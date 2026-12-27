# Upstream and dependency review for 1.27.13

Reviewed [upstream main](https://github.com/Soju06/codex-lb/commits/main/)
through [42fec2a2](https://github.com/Soju06/codex-lb/commit/42fec2a294d12088ec22a20ed4b8f00ea21e5a06),
the [open changes](https://github.com/Soju06/codex-lb/pulls) and
[recent issues](https://github.com/Soju06/codex-lb/issues) on December 27,
2026. The starting point in this fork is [v1.27.12](https://github.com/Lok3rn3t/codexLB-up/tree/v1.27.12).
The patches below were adapted locally. The linked pull requests were open
at review time.

## Compatibility changes

| Upstream evidence | Reproduction and local decision |
| --- | --- |
| [#2874](https://github.com/Soju06/codex-lb/pull/2874) by sudosz, `c37f2a65` | Six account or source route cases lost the model on failure. Retain observed metadata, fall back to the request model and cover this fork's separate raw error path. Preserve native framing and source settlement. |
| [#2876](https://github.com/Soju06/codex-lb/pull/2876) by Darafei Praliaskouski, `4a243775` | A refresh could drop the only mapping for a temporarily unavailable plan. Keep recent mappings, fetch with active accounts only and expire the saved snapshot normally if none can fetch. |
| [#2878](https://github.com/Soju06/codex-lb/pull/2878) by xieqiying, `2534da53` | The pending handoff path raised a local 503 without identifying it as a refusal before dispatch. Verify the status and error through the native HTTP route. The separate retry-circuit guard from [#2872](https://github.com/Soju06/codex-lb/pull/2872) already exists in the fork. |
| [#2880](https://github.com/Soju06/codex-lb/pull/2880) by gcs8, `f2c10e92` | Same-second SQLite rotation could discard the newest backup. Compare the sequence numerically, treat the database name literally and preserve the just-created backup even if the clock moves back. |
| [Issue #2881](https://github.com/Soju06/codex-lb/issues/2881) | The first local capacity rejection could bind a raw HTTP retry to an excluded account. Identify a refusal at the lease gate. Test alternate selection, an upstream 429 with the same code, a file owner and a connection failure. |
| [#2882](https://github.com/Soju06/codex-lb/pull/2882) by xieqiying, `206861bd` | A clean close before acknowledgment could strand a queued turn or time out its admission. Replay the older eligible turn first. Reuse the prepared turn and verify cancellation during both replay and resumed admission. |

[Issue #2596](https://github.com/Soju06/codex-lb/issues/2596) illustrates why
a leader cannot assume it has access to every replica's files. Keep prompt
capture opt-in and use a dedicated writable directory on each replica.
The dashboard stores the policy in the database. The preview describes
the replica that served the request. A read-only volume still needs an
operator to provide writable storage for recording or cleanup.

## Changes left out

- [#2875](https://github.com/Soju06/codex-lb/pull/2875) and [#2700](https://github.com/Soju06/codex-lb/pull/2700) expand replay eligibility. This fork already verifies transferred history. A client-supplied item shape cannot by itself establish ownership or permission to replay a partial answer.
- [#2867](https://github.com/Soju06/codex-lb/pull/2867) and [#2873](https://github.com/Soju06/codex-lb/pull/2873) depend on different bridge bookkeeping. Introducing a new recovery store would change routing and retention together.
- [#2869](https://github.com/Soju06/codex-lb/pull/2869) reduces historical content. The fork routes an oversized upload through HTTP when possible to retain the original payload.
- [#2871](https://github.com/Soju06/codex-lb/pull/2871) changes the Python WebSocket trust configuration. A change to trust roots needs a separate review across both transports.

## Dependencies and generated inputs

- uv 0.14.0 updated 13 locked packages. The set includes FastAPI 0.169.0, OpenAI 3.76.1, psycopg 3.3.11 and Pygments 2.21.1. The project retains its SQLAlchemy 2.0 constraint. The [2.1 migration guide](https://docs.sqlalchemy.org/en/21/changelog/migration_21.html) describes changed session behavior.
- Bun 1.5.0 updated the hook form resolvers, TanStack Query, i18next, Lucide, Radix UI, react-i18next, Vite and the minimatch override. Regenerated the frozen Bun lock and Nix dependency expression. Keep the native TypeScript compiler at 7.1.2 and the JavaScript API at 6.0.3 for the linter's peer requirement.
- Cargo updated 17 packages including compression codecs, zstd, thiserror and build tooling. Retain the pinned OpenAI WebSocket forks and reqwest 0.12.28 for the current proxy and TLS features. The Linux dependency graph still enables HTTP/2, SOCKS, proxy, native roots and WebSocket compression.
- Updated `nixpkgs` to `08188e722768` after reproducing the previous archive hash. Pinned [action-gh-release 3.1.1](https://github.com/softprops/action-gh-release/releases/tag/v3.1.1) by commit.
- The upstream metadata generator updated the fallback to [Codex 0.180.0](https://github.com/openai/codex/releases/tag/rust-v0.180.0). All 12 public model entries remained unchanged. The pricing snapshot adds `gpt-6.3-astra-law` and preserves the previous 119 entries.

## Deployment inputs

Verified registry metadata for Linux amd64 and arm64. The optional Compose
upgrade helper uses
`sha256:15c6b16e22de12685517ac871fff6d59da874dab2f43a913fdedeeca30285f52`.
Both platform configurations identify PostgreSQL 18.7. The upgrade profile,
major version, volumes and opt-in behavior stay unchanged. The supported
Dockerfile, Python 3.14.11, Rust 1.100.1, Bun, uv, distroless and bundled
PostgreSQL chart 18.12.34 references were current on their selected channels.

## Verification boundaries

Frozen Python installations and dependency checks succeeded on Python 3.13.18
and 3.14.11. At review time uv reported no known advisories for 146 packages,
Bun for 698 packages and OSV for 186 Cargo packages including two Git revisions.
These checks cover known reports at the time of the scan. They do not cover
the running container filesystem. The local Windows checks cover the native
worker, dashboard, Helm templates, migrations and loopback client tests.
Linux image builds, image scans, the Nix build, hosted CI and production
traffic remain separate release checks.
