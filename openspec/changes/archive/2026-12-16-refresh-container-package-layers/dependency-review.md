# Dependency review, 16 December 2026

## Application and build inputs

- The Python lock updates 14 of 146 third-party packages. Eight changes reach the standard image, including FastAPI 0.168.1, Uvicorn 0.57.0 and prometheus-client 0.27.0. Five reach the smaller environment. The builder uses uv 0.13.16.
- The dashboard updates eight direct dependencies. Its 79 changed Bun lock entries introduce 78 distinct package versions. All 759 resolved package hashes agree with the generated Nix expression.
- Cargo refreshes brotli, hyper-rustls, httpdate, jobserver, tracing and zlib-rs. The two WebSocket fork revisions are unchanged. The frozen builds retain the existing TLS features.
- The CodeQL upload and release-please actions use the full commit IDs of v4.39.7 and v5.0.3. The Helm PostgreSQL chart stays on 18.12.34.

Keep the SQLAlchemy upper bound and the current reqwest feature set until their migrations have separate coverage. TypeScript 6 supplies the JavaScript API used by tooling alongside the native TypeScript 7 compiler. Keep the Python 3.14 and PostgreSQL 18 deployment lines. No database major upgrade or Nix input refresh is part of this change.

## Package layer verification

An unchanged Python base digest allowed a warm build with only `--pull` to reuse the package installation layer. A repeat build with the named stage filter ran the upgrade. Both Dockerfiles now use the same three stage names. To reproduce locally, run the command below and repeat it with `-f Dockerfile.distroless` and a separate tag.

```sh
docker buildx build --pull --no-cache-filter rust-base,bun-base,python-base --load -t codex-lb:dependency-check .
```

On Linux amd64 the Rust, Bun and Python stages updated 11, 8 and 2 system packages respectively. The standard image's 87 installed Debian versions matched the signed trixie, trixie-updates and trixie-security indexes. Both `login.defs` and `passwd` advanced from the published 1.27.5 version `1:4.17.4-2+deb13u1` to `1:4.17.5-0+deb13u1` for [CVE-2026-150246](https://security-tracker.debian.org/tracker/CVE-2026-150246).

## Validation and remaining exposure

Both initial local amd64 builds started as unprivileged users, returned HTTP 200 on readiness, the dashboard and the accounts endpoint, then stopped cleanly. The builds used a working copy that also contained pending application changes. The published 1.27.5 image and selected build inputs were inspected for amd64 and arm64. The candidate still needs the normal arm64 build and runtime checks before publication.

The checks included the dashboard suite, targeted backend and PostgreSQL tests, the native transport and its Rust tests, frozen installs, wheel packaging, Helm rendering, Compose configuration, actionlint and a strict documentation build. Both Prometheus dependency configurations were tested. The missing-dependency fixture now covers dynamic imports even when the metrics extra is installed.

Trivy's 16 December database reported no remaining fixable OS findings in the three refreshed stages or the two local service images. The standard image still reported 13 distinct high-severity advisory IDs with no fixed version. The Rust builder also retains findings associated with kernel headers. The distroless package database omits shared libraries copied from the Python stage. The 992 regular files in the architecture-specific library directory matched the standard image by SHA-256. Review that stage's findings as well. A package match alone does not establish reachability.

The optional `pgautoupgrade` image still includes BusyBox 1.37.0-r31, affected by [CVE-2026-140044](https://nvd.nist.gov/vuln/detail/CVE-2026-140044). Alpine provides 1.37.0-r32. At review time the current 18-alpine tag resolved to the pinned multi-platform index. Recheck that helper before a major database migration and verify both architectures and a disposable volume before changing its digest. The ordinary Compose database uses a separate PostgreSQL image.

## Final lock verification

The last registry pass advanced two development packages (Hypothesis 6.177.0 and openai 3.71.0), two dashboard packages (@hookform/resolvers 7.0.21 and electron-to-chromium 1.5.508) and the brotli crate to 9.1.6. These five changes followed the local Docker runs above. Package integrity and OSV checks passed. The follow-up runs covered 419 Python tests, 612 dashboard tests and 30 Rust tests, plus Clippy. All 97 dashboard files matched the preceding local frontend build byte for byte. CI builds and scans the final container inputs on the pull request.
