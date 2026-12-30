# Configuration

codex-lb runs with zero configuration — every setting has a working default, and container vs. host environments are auto-detected. Configure only what a docs page for your scenario tells you to.

Settings are environment variables with the `CODEX_LB_` prefix, or a `.env.local` file next to the process. The commented sample lives at [`.env.example`](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/.env.example).

## The settings that matter

| Variable | Default | When to set it |
|----------|---------|----------------|
| `CODEX_LB_DATA_DIR` | `~/.codex-lb` (host) / `/var/lib/codex-lb` (Docker) | Move the data directory (DB, encryption key, archives) |
| `PORT` | `2455` | Change the listen port on host (uvx/local) runs — process environment only, not `.env.local` (env files map only `CODEX_LB_`-prefixed variables). In Docker the container always listens on 2455 (the entrypoint pins `--port 2455`); change the host side of the compose `ports` mapping instead (e.g. `"8080:2455"`) |
| `CODEX_LB_DATABASE_URL` | SQLite in the data dir | Use PostgreSQL — see [Database](database.md) |
| `CODEX_LB_ENCRYPTION_KEY_FILE` | auto-generated in the data dir | Pin the key location (recommended for Docker volumes and required to be shared across replicas) |
| `CODEX_LB_DASHBOARD_AUTH_MODE` | `standard` | `trusted_header` / `disabled` — see [Authentication](authentication.md) |
| `CODEX_LB_FIREWALL_TRUST_PROXY_HEADERS` | `false` | Behind a reverse proxy — see [Remote Access](deployment/remote.md) |
| `CODEX_LB_FIREWALL_TRUSTED_PROXY_CIDRS` | `127.0.0.1/32,::1/128` | CIDRs allowed to set `X-Forwarded-For` |
| `CODEX_LB_OAUTH_CALLBACK_HOST` | auto-detected (`0.0.0.0` in containers) | Rarely — bind the OAuth login callback explicitly |

## Everything else

The remaining settings (timeouts, connection pools, bulkheads, session bridge, leader election, observability, circuit breakers, ...) are advanced operational tunables with tested defaults. The full generated [settings reference](reference/settings.md) lists every variable with its type and default. Do not tune them unless the documentation for your specific scenario says so:

- [Deployment on Kubernetes / multi-replica](deployment/kubernetes.md)
- [Remote access and reverse proxies](deployment/remote.md)
- [Database backends](database.md)
- [Troubleshooting](troubleshooting.md)

Runtime behavior such as the routing strategy, upstream stream transport, per-account limits, the routing weights and overload isolation window (Settings → Advanced → Routing: in-flight penalty, leased-token weight, lease TTL, overload isolation seconds, error-rate weighting), and the upstream timeouts and request budgets (Settings → Advanced → Upstream timeouts: connect timeout, proxy/compact/transcription budgets, Responses stream request budget, HTTP session bridge request budget, stream idle timeout, downstream WebSocket idle timeout, SSE keepalive interval) is configured live in the dashboard under **Settings** — no restart required. The resilience toggles (soft drain, deterministic failover, circuit breaker) live there too, under **Settings → Advanced → Resilience**, as do the background job switches (Auth Guardian, automations scheduler, reset-credit polling) under **Settings → Advanced → Background jobs** — the loops read the value at the start of every cycle, so a pause applies on the next tick without a restart; their `CODEX_LB_*` variables remain a deprecated fallback for one release while the dashboard value is unset. The Codex session prewarm switch (one `generate=false` warm-up on the first turn of a new Codex session, one extra upstream request per new session) lives under **Settings → Advanced → Session bridge**; `CODEX_LB_HTTP_RESPONSES_SESSION_BRIDGE_CODEX_PREWARM_ENABLED` stays as the same kind of deprecated fallback. Per-model context window overrides are rows in **Settings → Advanced → Model catalogue** (slug → reported context window, clamped to the upstream `max_context_window`); a row wins over the `CODEX_LB_MODEL_CONTEXT_WINDOW_OVERRIDES` entry for its slug, and that variable remains a deprecated per-slug fallback for one release. The conversation archive toggle (**Settings → Advanced → Conversation archive**) is dashboard-managed as well: enabling it asks for confirmation, every effective on/off change is written to the audit log with the actor when the authentication mode carries one, and `CODEX_LB_CONVERSATION_ARCHIVE_ENABLED` remains a deprecated fallback while the dashboard value is unset; the archive directory stays environment-only because each replica writes its own local shard. The HTTP bridge operation spool retention (**Settings → Data retention**) is dashboard-managed too: the spool holds the raw request payloads and response events durable bridge recovery replays, so a shorter window deletes that prompt material sooner, and the API refuses a value below the longest window in which a spooled operation can still be replayed (it names the binding term). If the environment alias alone already sits below that floor — a state no dashboard save ever passed — startup warns about it and the dashboard still accepts changes that do not make it worse, while refusing any that would deepen it; `CODEX_LB_HTTP_RESPONSES_SESSION_BRIDGE_OPERATION_SPOOL_RETENTION_SECONDS` remains a deprecated fallback for one release. While a setting is still inherited, the dashboard's "Inherited from environment" badge shows the value of the replica that served the page, so on a multi-replica deployment whose replicas disagree it is not the whole picture — setting the value in the dashboard is what makes it identical everywhere.

## Conversation archive

Leave **Archive upstream conversations** off for normal use. Enable it briefly
in **Settings → Advanced → Conversation archive** to inspect a request in
the request log. The proxy records full prompts, replies, streamed events
and WebSocket frames, including embedded files and screenshots. It redacts
credential headers. Treat the files and any backups as sensitive.

Global recording defaults to **off**. For a single key, keep it off and select
**Archive full conversations** in the [key editor](api-keys.md#investigate-a-key-with-full-conversation-recording).
Global recording covers every supported request, including keys with the
individual option off. To stop recording altogether, turn off the global
switch and each individual opt-in. A saved dashboard choice takes precedence
over the deprecated `CODEX_LB_CONVERSATION_ARCHIVE_ENABLED` fallback.
Existing files follow the separate **Automatic cleanup** policy even when
the replica is idle.

| Setting | Default | How it works |
| --- | --- | --- |
| Keep for (days) | **14** | Remove files once the entire UTC hour or legacy day is at least this old. Accepts 0–3650. |
| Size limit per replica (MiB) | **0** | After age cleanup, remove the oldest closed files until the stored size meets this target. Accepts 0–1048576. |

Zero disables the corresponding rule. Set **both** to zero to keep all files.
For a 2 GiB target and up to two weeks of history, set **14** and **2048**.
Size pressure can remove younger files. An active file counts toward the
target and stays protected, so the archive can temporarily exceed the limit.
`CODEX_LB_CONVERSATION_ARCHIVE_QUEUE_MAX_BYTES` controls the writer's memory queue.

Use **Preview cleanup** for an estimate on the serving replica. Edit the limits,
select **Review changes**, then confirm to save them for every replica.
Preview requires `conversations:read`. Saving also requires dashboard write
access. File counts can change after the preview. Each replica runs the first
check about a minute after startup, then waits a minute between passes.
**The first check includes files created before the upgrade.**
Back up any files you need outside the archive directory before starting the new version.

Each replica needs a dedicated local directory. The default is
`<data_dir>/conversation-archive`, normally `~/.codex-lb/conversation-archive`
on a host and `/var/lib/codex-lb/conversation-archive` in Docker. The read-only
path in Settings reflects `CODEX_LB_CONVERSATION_ARCHIVE_DIR` on that replica.
Cleanup recognizes `YYYY-MM-DDTHH.jsonl.gz`, legacy `YYYY-MM-DD.jsonl.gz` and
their uncompressed equivalents. It skips links, subdirectories, future files,
pending writes and recovery copies. It leaves the database, request logs,
session ownership, HTTP bridge replay data and encryption key alone.

### Offline preview

With all writers stopped, run the standalone helper from the source tree
with Python 3.13 or newer. Supply the archive subdirectory on the host.
The following example assumes a Docker volume named `codex-lb-data` and
the default in-container archive path.

```sh
archive="$(docker volume inspect --format '{{ .Mountpoint }}' codex-lb-data)/conversation-archive"
python3 app/core/retention/archive.py "$archive" --days 14
```

The command reports counts and bytes using file metadata. It reads no
conversation bodies. Review the path and results, back up any needed files,
and add `--apply` only if you intend to delete the selected files permanently.
Use `--max-mib 2048` to include a 2 GiB target. The helper works with older
archive files and leaves dashboard settings unchanged.

For automated configuration, send only the fields you want to change to
`PUT /api/settings`. For example, `{"conversationArchiveRetentionDays": 14, "conversationArchiveMaxMib": 2048}`
sets both limits. Sending `null` resets that field to its default. For a
read-only estimate, use `GET /api/conversation-archive/retention-preview?days=14&maxMib=2048`.

See the [data retention specification](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/data-retention)
and [conversation recording specification](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/proxy-runtime-observability).

## Where settings live

The dashboard is the primary configuration surface. Environment variables are for two things only: values needed before the database is reachable (data directory, database URL, encryption key, port) and values that legitimately differ between replicas (advertise URLs, trusted-proxy CIDRs, bind hosts). Everything an operator might change while the proxy is running — caps, timeouts, retries, feature toggles, retention — belongs in the dashboard and takes effect on every replica without a restart. Where a dashboard setting also has an environment fallback, precedence is fixed: code default, then environment, then a value set in the dashboard; the environment never overrides a value you set in the dashboard, and clearing the dashboard value returns to the environment (or default). When scripting `PUT /api/settings`, send only the fields you intend to change: effective values echoed back from `GET` are stored as explicit dashboard values.

This is the placement rule for new and migrated settings. Environment-only values that remain are bootstrap and per-replica topology (T0/T1) and the incident-debug switches (T4), plus the deprecated aliases of settings the dashboard already owns. The fork ignores both legacy [anonymous telemetry](telemetry.md) variables and stored consent. The [settings reference](reference/settings.md) lists what is currently read from the environment; the `MIGRATING` registry in `app/core/config/tiers.py` that tracked the remaining moves is now empty — every behaviour tunable either has a dashboard home or became a fixed constant. The rule, the tier of each setting, and the deprecation path for environment variables are specified in [configuration-tiers](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/configuration-tiers).

---

*Specs: [deployment-installation](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/deployment-installation) · [replica-operations](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/replica-operations) · [configuration-tiers](https://github.com/Lok3rn3t/codexLB-up/tree/codexLB-up/openspec/specs/configuration-tiers)*
