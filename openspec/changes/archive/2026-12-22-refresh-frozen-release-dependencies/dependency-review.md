# Dependency review on December 22, 2026

This change follows the stable 1.27.11 tag. The tagged lockfiles and
published container images retain their original dependency versions.

## Package resolution

- uv 0.14.0 updated FastAPI to 0.168.4, fastapi-cli to 0.0.35, hyperframe to 6.2.1, backrefs to 8.3.3 and pymdown-extensions to 14.0.1. The project keeps the SQLAlchemy 2.0 line. Moving to [2.1](https://docs.sqlalchemy.org/en/21/changelog/migration_21.html) would change session autoflush behavior.
- Bun 1.5.0 updated the resolver, i18next, Zustand, globals, MSW, typescript-eslint, Vite and the minimatch override. Two frozen installs reproduced the Nix expression. The native TypeScript compiler is 7.1.2. The JavaScript API is still 6.0.3 because typescript-eslint 8.77.0 requires a version below 6.1.
- The native worker uses Tokio 1.55.0 and libc 0.2.192. Tokio now references windows-link 0.101.0. The two OpenAI WebSocket fork revisions match their respective heads. The locked Linux feature graph retains proxy support, deflate and native trust roots. The [reqwest 0.13 feature set](https://docs.rs/crate/reqwest/0.13.5/features) lacks the current `rustls-tls-native-roots-no-provider` option. This refresh keeps 0.12.28.
- Both CI commands use OpenSpec 2.4.2. The nixos-unstable input now points to `23bf3288d87f`. Recomputing the previous archive hash reproduced the old Nix lock entry. The other four direct inputs and the 25 GitHub Actions pins matched their release channels.

## Images

Verified Linux amd64 and arm64 manifests for 13 image references. The Dockerfile
frontend, Rust 1.100.1, Python 3.14.11, uv 0.14.0, Bun 1.5.0 and Debian 13
distroless base stay on their existing channels. Debian and Alpine packages
are refreshed during CI and release builds. The bundled PostgreSQL chart
remains at 18.12.34.

The optional Compose upgrade helper now uses index
`sha256:2d289087b20924322e97841d845f03ad7e6df921f736d813f62c7f28e7eee3a1`.
Both platform configurations identify PostgreSQL 18.7. The upgrade profile,
one-shot flag, database major and data volume are unchanged. Reading the
registry metadata does not run a database upgrade.

## Verification

- Frozen Python install with all dependency groups and extras, `uv pip check`, Ruff, Linux-targeted ty and the strict documentation build. The native workspace passed 33 tests.
- On the merged 1.27.11 code with the updated dependencies, CPython 3.14.11 passed 1,284 focused tests plus 200 native transport and deployment tests. The [Windows cancellation check](../../../specs/release-management/context.md#windows-socket-cleanup) covers a separate interpreter issue reproduced with both Tokio versions.
- The manual Windows workflow checks both supported Python series. Each fresh environment passed 135 tests and imported the application on CPython 3.13.18 and 3.14.11. Four SQLite tests compare the path with forward slashes on both platforms and still check the exact normalized URL.
- All 174 loopback scenarios passed with the official Codex 0.179.0 app server, Desktop initialization and a simulated provider. The 17,653,174-byte input used HTTP and the quota tests completed eligible follow-ups on another account.
- The dashboard passed lint, type checking, the production build, 1,751 Vitest tests and 10 Chromium checks against a disposable local service.
- At review time uv reported no advisories for 146 packages, Bun for 698 packages and OSV for 184 crates.io entries and two Git revisions. CI checks the Linux build, Nix derivation, container scans and deployment behavior.
