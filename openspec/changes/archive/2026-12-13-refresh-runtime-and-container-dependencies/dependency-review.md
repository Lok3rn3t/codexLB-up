# Dependency review for 1.27.4

Checked the release inputs against PyPI, npm, crates.io, the OpenAI WebSocket forks, GitHub tags and official image registries on December 13, 2026.

## Python

`uv lock --upgrade` resolved 147 packages. Both `uv lock --check` and `uv pip check` passed. The pre-commit Ruff revision matches the lock.

| Package | From | To |
| --- | --- | --- |
| fastapi | 0.166.0 | 0.168.0 |
| fastapi-cloud-cli | 0.29.1 | 0.29.2 |
| filelock | 4.4.2 | 4.5.3 |
| hypothesis | 6.170.40 | 6.173.2 |
| idna | 3.21 | 3.22 |
| openai | 3.66.0 | 3.68.0 |
| pyotp | 2.12.4 | 2.12.5 |
| pytest-xdist | 3.8.0 | 3.9.0 |
| python-discovery | 1.9.11 | 1.9.12 |
| ruff | 0.17.6 | 0.17.7 |
| ty | 1.3.0 | 1.4.0 |
| virtualenv | 21.17.2 | 21.17.5 |

## Frontend

Bun 1.4.5 updated 33 packages including transitive dependencies. A frozen install, regeneration of `frontend/bun.nix`, type checking, lint, the production build and the dashboard test suite passed. Bun audit reported no moderate or higher advisories across 697 packages.

| Direct package | From | To |
| --- | --- | --- |
| @hookform/resolvers | 7.0.13 | 7.0.15 |
| i18next | 27.2.11 | 27.2.12 |
| lucide-react | 1.89.0 | 1.91.0 |
| @playwright/test | 1.65.2 | 1.66.0 |
| eslint | 10.16.0 | 10.17.0 |
| jsdom | 31.1.0 | 31.2.0 |

## Rust

Cargo updated ten packages compatible with Rust 1.100 and removed `fs_extra`. Checked the locked metadata with Rust 1.100.1. The existing native handshake and the container worker build remain mandatory. rustls 0.23.49 deprecated the implicit client builder. Native WebSocket connections now use the installed provider with an AWS-LC fallback, the same safe protocol versions and the native root store. Incompatible protocol settings propagate as TLS errors.

| Crate | From | To |
| --- | --- | --- |
| aws-lc-rs | 1.19.0 | 1.20.0 |
| aws-lc-sys | 0.47.0 | 0.48.0 |
| cc | 1.13.0 | 1.14.0 |
| find-msvc-tools | 0.1.17 | 0.1.18 |
| indexmap | 2.14.2 | 2.15.0 |
| mio | 1.2.5 | 1.2.6 |
| rustls | 0.23.48 | 0.23.49 |
| socket2 | 0.6.5 | 0.6.7 |
| tokio | 1.54.1 | 1.54.2 |
| tracing-core | 0.1.36 | 0.1.37 |

## Docker, Compose, Helm and Nix

- Both Dockerfiles use uv 0.13.15, up from 0.13.13. The pip launcher cleanup handles Python 3.14 and future minor versions. The existing fresh pulls and vulnerability gates remain enabled.
- Python 3.14.11 slim trixie, Rust 1.100.1 slim trixie, Bun 1.4.5 alpine, Dockerfile frontend 1.29.0 and Debian 13 distroless nonroot were current on the checked channels. The uv and distroless indexes include Linux amd64 and arm64.
- Compose keeps PostgreSQL 18 alpine and updates the opt-in upgrade image to the verified multi-platform digest `sha256:7ce2bce9d3361febd8242de78c3cc6bf2c5051b74f05a46e714c699815f692f1`. No volume path or database major changed.
- The Bitnami PostgreSQL dependency advances from 18.12.33 to 18.12.34 (PostgreSQL 18.7.0). The registry manifest and chart layer hashes were verified. The lock digest calculation also reproduced the previous Helm lock. BusyBox 1.38 remains the current minor for the Helm test pod.
- Updated the direct `nixos-unstable` input to [a349d4b](https://github.com/NixOS/nixpkgs/commit/a349d4b3ce421fa2a68b233bf13609665ebf0884). A local NAR hash calculation reproduced the previous archive's SHA-256 before hashing the new archive. The other direct inputs match their upstream revisions. Transitive inputs of bun2nix follow its [2.1.2 lock](https://github.com/nix-community/bun2nix/blob/2.1.2/flake.lock).

## Workflow pins

Full commit pins match these upstream tags. The Node 26.15.0 LTS and Bun 1.4.5 versions remain current.

| Action | From | To |
| --- | --- | --- |
| setup-uv | v10.4.0 | v10.4.2 |
| cargo-deny-action | v2.1.4 | v2.1.5 |
| codeql-action | v4.39.5 | v4.39.6 |
| release-please-action | v5.0.0 | v5.0.2 |
| action-gh-release | v3.0.4 | v3.0.6 |

## Compatibility boundaries

- The project explicitly requires SQLAlchemy below 2.1. Version 2.0.59 is current in that line. Upgrading to 2.1 changes session autoflush semantics and requires a database migration review.
- reqwest stays on 0.12.28 to preserve the native-root TLS verification path. The 0.13 feature migration requires transport and certificate validation.
- The patched OpenAI WebSocket dependencies match the heads of [proxy-support](https://github.com/openai-oss-forks/tokio-tungstenite/commit/7a920470d62138955446b64220c7609e46ad770e) and [signal-plus-proxy](https://github.com/openai-oss-forks/tungstenite-rs/commit/e19950ef7828cb311e6d51a6bedcebf0192e055c). They supply the proxy, compression and logging behavior needed by the worker.
- The native TypeScript 7.0.2 compiler runs the build and type checks. TypeScript 6.0.3 provides the JavaScript compiler API for tooling.
- Local tests ran on Windows. Linux CI supplies the native checks for Docker, Cargo, Nix, Helm rendering, kind installation and SWC. The release workflow independently verifies both Linux architectures before promoting the image.
