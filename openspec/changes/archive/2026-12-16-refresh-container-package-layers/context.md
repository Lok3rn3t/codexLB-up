# Keeping distribution packages current

BuildKit can reuse a RUN instruction when the command and input layers have not changed. Pulling a base tag can still return the same manifest after a Debian or Alpine update.

Both Dockerfiles isolate package upgrades in three short base stages. The service and the Python builder share the updated Python base in the standard image. The distroless runtime gets its shared libraries from that builder. The workflow bypasses layer reuse on the three upgrade stages while keeping Rust, uv and Bun cache mounts.

For example, a new Debian security build of passwd should be installed on a repeat build even if the Python manifest is unchanged. If the package repositories are unavailable, retry the build once connectivity returns. For a local refresh use the same Buildx stage filters or run a clean Compose build with --pull and --no-cache.
