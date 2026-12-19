# Dependency review

## Runtime and tooling

- The Python lock updates 33 packages, including FastAPI 0.168.3, Starlette 1.11.2, python-multipart 0.0.37, OpenTelemetry 1.46.2, openai 3.74.1, Ruff 0.17.8 and ty 1.5.0. The SQLAlchemy 2.0 constraint stays in place. The rollup join now uses the documented neutral `true()` argument for a dynamic conjunction. An empty filter still returns the watermark.
- The frontend updates 12 direct dependencies and the minimatch override. TypeScript 7.1.2 runs through the native compiler alias. Tools using the JavaScript compiler API still use TypeScript 6.0.3. The new Bun lock and generated Nix expression agree on a second frozen install.
- Cargo resolves cc 1.15.0 and smallvec 1.16.7. The OpenAI WebSocket fork revisions match their repository heads. The native worker retains its pinned TLS features and reqwest 0.12 line.
- The [Codex 0.179.0 release](https://github.com/openai/codex/releases/tag/rust-v0.179.0) and npm agree. The metadata generator reproduced all 12 public models and 119 prices. Only the model source URL, client version and generated settings reference changed. No instructions or pricing values changed.

## Images and automation

The standard and distroless builds use uv 0.14.0 and Bun 1.5.0. Verified Linux amd64 and arm64 child manifests for both, Python 3.14.11, Rust 1.100.1, the Dockerfile 1.29.0 frontend and the Debian 13 distroless base. The PostgreSQL 18 upgrade helper digest and the bundled PostgreSQL chart 18.12.34 remain current. No database major, data volume or migration changed.

Checked the 25 GitHub Actions repository pins. Updated upload-pages-artifact to 5.0.1, release-please-action to 5.0.4 and action-gh-release to 3.1.0. All three remain pinned by full commit ID.

## Local checks

- Frozen Python install with optional dependencies and all groups, `uv pip check`, Ruff and ty targeting Linux. The Windows host used the Linux uvloop package for static analysis.
- 433 focused Python tests, 1,751 dashboard tests and 10 Chromium smoke tests with an isolated SQLite database. The Python SDK guide sent the expected authenticated Responses request to a local endpoint.
- `uv audit --locked` and `bun audit` reported no known advisories in their respective selections of 146 and 699 packages. This is a point-in-time result.
- Helm dependency resolution and lint, validation of both Compose files, actionlint, Cargo formatting and locked metadata checks. Linux compilation, the Nix build, image checks and the remaining tests run in CI.
