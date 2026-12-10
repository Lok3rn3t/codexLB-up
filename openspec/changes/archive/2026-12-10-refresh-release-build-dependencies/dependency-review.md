# Dependency review

Versions were checked against PyPI, npm, crates.io, official tool releases, and container registry metadata on December 10, 2026.

## Python

| Package | Previous | Updated |
| --- | --- | --- |
| distlib | 0.4.4 | 0.4.5 |
| fastapi | 0.165.2 | 0.166.0 |
| fastapi-cloud-cli | 0.29.0 | 0.29.1 |
| filelock | 4.3.3 | 4.4.2 |
| hypothesis | 6.170.33 | 6.170.40 |
| platformdirs | 4.14.9 | 4.14.10 |
| protobuf | 7.36.2 | 7.37.0 |
| psycopg | 3.3.9 | 3.3.10 |
| psycopg-binary | 3.3.9 | 3.3.10 |
| python-discovery | 1.9.10 | 1.9.11 |
| sentry-sdk | 3.0.2 | 3.1.0 |
| uvloop | 0.23.0 | 0.24.0 |
| virtualenv | 21.16.0 | 21.17.2 |

## Rust

| Package | Previous | Updated |
| --- | --- | --- |
| hyper-util | 0.1.21 | 0.1.22 |
| schannel | 0.1.30 | 0.1.31 |
| serde | 1.0.229 | 1.0.230 |
| serde_core | 1.0.229 | 1.0.230 |
| serde_derive | 1.0.229 | 1.0.230 |

## Frontend direct

| Package | Previous | Updated |
| --- | --- | --- |
| @hookform/resolvers | ^7.0.12 | ^7.0.13 |
| @tanstack/react-query | ^5.108.6 | ^5.108.7 |
| lucide-react | ^1.88.0 | ^1.89.0 |
| @testing-library/user-event | ^14.6.14 | ^14.6.15 |
| @types/node | ^26.6.11 | ^26.6.12 |
| jsdom | ^31.0.1 | ^31.1.0 |
| vite | ^8.4.1 | ^8.4.2 |

## Container and build inputs

- Python container stages: 3.14.10 to 3.14.11 on Debian trixie.
- Rust CI/container toolchain: 1.100.0 to 1.100.1; the 1.100 minimum remains compatible.
- Dockerfile frontend: 1.7 to 1.29.0; CI and release builds explicitly pull selected base tags.
- Node.js: 26.14.0 to 26.15.0 LTS.
- Compose frontend: Bun 1.4.4 to 1.4.5, matching the images and CI.
- Distroless uv: 0.13.10 to 0.13.13, matching the main image.
- PostgreSQL Helm dependency: 18.12.28 to 18.12.33 (PostgreSQL 18.7.0); database major version remains 18.

## Compatibility holds

- SQLAlchemy stays at the newest allowed 2.0 release, 2.0.59. Moving to 2.1 changes autoflush behavior and exceeds the existing explicit <2.1 contract.
- reqwest remains 0.12.28 because 0.13 changes the native-root TLS feature and verification path. A separate transport migration needs certificate and error-classification coverage.
- The two OpenAI WebSocket fork revisions match their current branch heads; the registry's 0.30 packages do not replace their required proxy, compression, and payload-free logging patches.
- TypeScript 7.0.2 already drives type checks. The separate TypeScript 6.0.3 package remains for JavaScript compiler-API consumers in the tooling ecosystem.
- Bun 1.4.5, uv 0.13.13, and hatchling 1.33.0 were already current. Existing immutable Nix inputs remain reproducible; the generated Bun/Nix dependency expression is refreshed and must pass the Nix CI job.

## Local platform constraints

Windows application control blocks the Helm executable. The chart archive was downloaded from OCI and verified against its layer SHA-256. Chart.lock uses Helm's canonical HashReq algorithm, first checked against the existing lock. Linux CI must validate it through Helm dependency build, lint, template, schema, and kind installation checks.
The local frontend checks use SWC's official WASM implementation; shipped Linux build configuration is unchanged. Linux CI runs native SWC and all Hypothesis tests.
