# Dependency review for 1.28.0

## Package resolution on December 30, 2026

- uv 0.14.0 updated FastAPI to 0.170.4, AnyIO to 4.17.0, annotated-types to 0.9.0, httpcore2 and httpx2 to 2.18.4, pymdown-extensions to 14.1 and Typer to 0.32.0. The project still requires SQLAlchemy below 2.1.
- Bun 1.5.0 resolved React Query 5.109.0, React Hook Form resolvers 7.1.0, Lucide 1.97.0, typescript-eslint 8.79.0 and minimatch 11.0.31. The native compiler stays on 7.1.2. The parser requires the TypeScript API below 6.1, so its separate JavaScript package remains on 6.0.3. The frozen install and Nix package list use the same lock.
- Cargo updated nine packages and added two compression dependencies. Keep the pinned WebSocket forks for proxy and deflate support. The compiler in CI, the audit and both container builds now matches the 1.101.0 workspace toolchain. The minimum supported compiler remains 1.100.
- CI uses OpenSpec 2.5.0 for both changed and canonical specifications. The nixos-unstable lock advances to `c4761e97a7a1`. The old archive reproduced the previous Nix hash. The existing Codex 0.180.0 snapshot stays in place.

## Container inputs

Verified Linux amd64 and arm64 registry manifests for the build and runtime inputs. The standard and distroless Dockerfiles use the Rust 1.101.0 slim Trixie builder. Python 3.14.11, Bun 1.5.0, uv 0.14.0, Debian 13 distroless and the PostgreSQL 18 chart stay on their existing channels.

The optional Compose upgrade profile uses the PostgreSQL 18.7 helper index
`sha256:0b2ce0942fc0f6d84a5a43ddb86e560a3de913caebbd950bf3a6d00e74e550d6`.
Both platform configurations retain the same entrypoint and PostgreSQL major. This review read registry metadata only. No upgrade helper was run against a user volume.

## Verification

- Frozen Python 3.13.18 and 3.14.11 installs passed dependency checks. The focused API and CI contracts passed on both versions. After integrating the archive feature, 193 checks passed again on 3.14.
- ESLint, the production build and all 1,762 dashboard tests passed on the combined branch.
- Rust formatting, 33 tests, Clippy and the locked release build passed locally.
- uv checked 146 packages, Bun checked 698 packages and OSV checked 188 external Cargo packages plus both Git revisions. No advisories were reported for those queries. Repeat audits during future builds.

A rollback of this dependency update restores the prior lockfiles, toolchains and image references together. The update itself adds no database migration.
