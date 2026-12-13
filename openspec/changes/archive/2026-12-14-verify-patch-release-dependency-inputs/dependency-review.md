# Release dependency review

Registry, source and toolchain checks ran on December 13, 2026 UTC. The package managers resolved the release manifests in an isolated directory before applying changes.

## Updated inputs

| Input | Prior | Selected |
| --- | --- | --- |
| @hookform/resolvers | 7.0.15 | 7.0.16 |
| react-day-picker | 10.0.2 | 10.0.3 |
| jsdom | 31.2.0 | 31.3.0 |
| whatwg-url | 17.3.1 | 17.3.2 |
| character-entities | Added by jsdom | 2.0.2 |
| @fission-ai/openspec | 2.2.0 | 2.4.1 |

The Bun lock and generated Nix expression use the same resolutions. A frozen install, type checking, lint and a production build passed with Bun 1.4.5 and Node 26.15.0 LTS. Bun audit reported no moderate or higher advisories across 698 packages. Both CI invocations now use OpenSpec 2.4.1. Its strict change check and all 68 canonical capabilities passed.

## Containers, charts and automation

Updated the opt-in Compose helper `pgautoupgrade/pgautoupgrade:18-alpine` to `sha256:f085a7dcb0a6cb3d2531f5fd6496e1d91534d26c96402a0530db9d6df66708af`. Verified the index bytes by tag and digest and the child manifests by SHA-256 for Linux amd64 and arm64. PostgreSQL 18 and the data mount remain unchanged. This service handles major-version upgrades. An application schema migration alone does not require it.

Python 3.14.11 slim trixie, Rust 1.100.1 slim trixie, Bun 1.4.5 alpine, uv 0.13.15, the Dockerfile frontend 1.29.0 and Debian 13 distroless nonroot remain current on the selected channels. Both runtime builds refresh distribution packages. The release still pulls base images and scans the built image.

Helm 4.3.3 resolved the locked PostgreSQL chart 18.12.34 to `sha256:a33b9f5e63eb6c0ab99f7781846d80af293e3ad34d31455389978875489531d4`. Chart lint and rendering tests passed. BusyBox 1.38, kind 0.33.0, kubeconform 0.8.0 and Python build 1.6.1 were current. Checked all 25 GitHub Actions repository pins, five direct Nix inputs and both OpenAI WebSocket fork branches against their upstream refs.

## Compatibility and metadata

- Python resolved 147 packages without changing the lock. `uv pip check` passed and `uv audit --locked` reported no known vulnerabilities in 146 packages. SQLAlchemy 2.0.59 remains within the explicit `<2.1` requirement. Moving to 2.1.10 changes session autoflush behavior.
- Cargo selected no further compatible updates. Checked 183 crates.io lock entries for newer versions and yanked releases. Keep reqwest 0.12.28 with the existing native-root TLS features. The 0.13 series changes that feature contract. The two patched WebSocket crates retain proxy and compression support.
- TypeScript 7.0.2 provides the native compiler through the `@typescript/native` alias. Tooling requiring the JavaScript API uses TypeScript 6.0.3.
- The latest stable Codex release and npm both reported 0.177.4. Refreshing the 12 public models and 119 prices produced no changes.
