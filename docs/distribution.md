# codexLB-up

codexLB-up is a maintained fork of [Soju06/codex-lb](https://github.com/Soju06/codex-lb),
a load balancer and OpenAI-compatible proxy for ChatGPT accounts with a usage
dashboard. This distribution includes audited security and compatibility fixes.
It is published independently by [Lok3rn3t](https://github.com/Lok3rn3t/codexLB-up).

**Existing installations need a maintenance window.** Read the
[1.28.0 upgrade steps](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/distribution.md#upgrading-to-1280)
before starting this release against an existing database.

## Install and run

Requires Python 3.13 or newer. Run the release in an isolated environment with uv:

```sh
uvx --from "https://github.com/Lok3rn3t/codexLB-up/releases/download/v1.28.0/codexlb_up-1.28.0-py3-none-any.whl" codex-lb
```

Or install it inside a dedicated Python virtual environment:

```sh
python -m pip install "https://github.com/Lok3rn3t/codexLB-up/releases/download/v1.28.0/codexlb_up-1.28.0-py3-none-any.whl"
codex-lb --help
codex-lb
```

The `codexLB-up` distribution provides the commands `codex-lb` and
`codex-lb-db`. Use a separate environment from the upstream `codex-lb` package
because both distributions provide the same Python modules and commands.
The wheel and source distribution include the compiled dashboard.

## Docker

Published images support Linux `amd64` and `arm64` and include the native egress
worker. Stable releases publish exact version, major/minor, and `latest` tags.

```sh
docker volume create codex-lb-data
docker network inspect codex-lb-net >/dev/null 2>&1 || docker network create codex-lb-net
docker run -d --name codex-lb --restart unless-stopped \
  --network codex-lb-net \
  -p 127.0.0.1:2455:2455 -p 127.0.0.1:1455:1455 \
  -v codex-lb-data:/var/lib/codex-lb \
  ghcr.io/lok3rn3t/codexlb-up:1.28.0
```

Open the dashboard at `http://localhost:2455`. The volume stores the database,
encryption key, and account data. Docker Compose examples are available in the
[repository](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/docker-compose.prod.yml).

## Helm

Pull the chart from GHCR. It uses the fork image by default.

```sh
helm pull oci://ghcr.io/lok3rn3t/charts/codex-lb --version 1.28.0
```

Follow the [chart installation guide](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/deploy/helm/codex-lb/README.md)
for bundled or external PostgreSQL and cluster configuration.

## Checking for updates

Since 1.27.3 the dashboard footer checks the [latest stable fork release](https://github.com/Lok3rn3t/codexLB-up/releases/latest).
Older builds checked the original project. The server caches a successful
check for six hours and retries failures after 15 minutes when queried.

The notification links to the release notes. Install releases manually.
If you configured the optional 1.27.7 service,
[retire it before upgrading](https://lok3rn3t.github.io/codexLB-up/updates/#retire-the-1277-service).
Changing the application leaves that independent service running.

<a id="upgrading-to-1277"></a>

<a id="upgrading-to-1278"></a>

<a id="upgrading-to-1279"></a>

<a id="upgrading-to-12710"></a>

<a id="upgrading-to-12711"></a>

<a id="upgrading-to-12712"></a>

<a id="upgrading-to-12713"></a>

## Upgrading to 1.28.0

**From 1.27.13, schedule a maintenance window for two schema migrations.**
The first adds `api_keys.sync_account_limit_resets` and the optional
`api_key_limits.account_reset_sync_after` timestamp. The second adds
`api_keys.conversation_archive_enabled`. Existing keys start with both
options off. The upgrade preserves usage counters and the global recording
setting. Neither migration backfills rows or reads the conversation archive.
Schema locks can delay startup. See the [migration rehearsal](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/openspec/specs/release-management/releases/1.28.0.md#migration-rehearsal).

To investigate one key, leave global recording off and enable
**Archive full conversations** on that key. With global recording on, the proxy
still records all supported traffic. [Quota recovery](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/routing.md#codex-quota-recovery)
uses short-lived proofs and works with both recording switches off.

**Back up any conversation archives you need before starting 1.28.0.**
Recording stays off by default. Each replica starts checking its own directory
about a minute after startup, including when recording is off. The first check
can permanently delete existing files whose entire UTC hour or day ended at
least 14 days ago. Downgrading cannot restore them. To preserve everything,
move the archive outside the configured directory while writers are stopped,
set both limits to zero after startup, then restore the files while stopped.
See [archive settings and offline preview](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/configuration.md#conversation-archive).

**If you set up the separate 1.27.7 operator**, disable automatic installation
and save the policy before upgrading. Confirm that it is idle and traffic
is open, then [disable the service](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/updates.md#retire-the-1277-service).
A standard installation requires no service changes. The dashboard and
Python package no longer include deployment controls.

**Schedule one maintenance window for all writers sharing the database.**
Install the release manually. Upgrades from **1.27.6 through 1.27.12**
also add two nullable columns to `dashboard_settings` for archive age and size.
The migration preserves the recording setting and leaves files untouched.
From **1.27.5**, the [account migration](#upgrading-to-1276)
adds two quota reserve settings and an optional subscription end date.

**From 1.27.3 or 1.27.4**, you can go directly to 1.28.0. Complete the
[credit migration preflight](#upgrading-to-1275) below first. The new release
applies all pending migrations in order. Old and new writers use different
credit units, so running them together can corrupt counters.

1. Pause traffic and scheduled work. Let requests finish and settle credit
   reservations on the old version. If crossing 1.27.5, keep the old instance
   available until the preflight query below returns no rows.
2. Stop all application writers, including background workers. Keep the
   database available. Back up the database, data directory, encryption key
   and deployment configuration together. Check that you can restore them.
3. Upgrade the application and native worker together. For Python, run
   `python -m pip install --upgrade "codexLB-up==1.28.0"` in the service
   environment. For Docker, use `ghcr.io/lok3rn3t/codexlb-up:1.28.0` with the
   existing storage, network and secrets. For Helm, use chart version 1.28.0
   and follow the [maintenance steps](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/deploy/helm/codex-lb/README.md#crossing-the-1275-credit-migration).
   Its migration job runs before the workload update.
4. Apply any pending migrations once, on one upgraded instance at startup or
   in the Helm job. Check `/health/ready` before starting the other replicas.
   Compare existing key counters and limits with the pre-upgrade values.
   Check the global recording switch and the two new options in the key
   editor. Verify the account list, request history and speed controls
   before restoring traffic. Reconnect long-lived clients.
5. On Auto, check that your reverse proxy forwards
   `x-codex-websocket-max-message-bytes` on an ordinary Responses upgrade.
   See [large Codex requests](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/routing.md#large-codex-requests)
   for client fallback and HTTP 413 checks.
6. Send a short Codex turn and a follow-up in the same thread. If a quota
   rejection interrupts the turn, check [recovery conditions](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/routing.md#codex-quota-recovery)
   before retrying.
7. For a speech client, request `GET /v1/models/gpt-4o-transcribe` with
   its own key. Check the [audio setup](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/client-setup.md#audio-transcription)
   if the lookup returns 404. The subscription entry needs an active
   account in the key's scope. A key explicitly assigned to an enabled
   audio source serving the same ID can use that source independently.

For rollback, stop all writers and restore the matching database, key and
data backup before starting the old image or package. Downgrading the two
new revisions removes the per-key settings and synchronization timestamp.
Restoring a backup discards later writes. Keep an independent backup until
you have verified the deployment.

## Upgrading to 1.27.6

The same account migration runs when you upgrade directly from 1.27.5 to
1.28.0. Existing accounts start with both reserves off and no end date.
Downgrading this migration removes all three settings. A later upgrade
recreates them with their defaults.
[Migration timings](https://github.com/Lok3rn3t/codexLB-up/blob/v1.27.6/openspec/specs/release-management/releases/1.27.6.md#account-migration-rehearsal)

In **Accounts → Routing and reserves → Edit**, a weekly reserve of 15%
stops new dispatches at 85% reported use. Zero disables that reserve.
The subscription end date is optional and entered manually. It does not
control routing. [Routing and quotas](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/routing.md)
and [key usage periods](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/api-keys.md#view-usage-by-period)
describe these controls. Continue with the [maintenance steps](#upgrading-to-1280).

## Upgrading to 1.27.5

The following preflight applies when crossing 1.27.5 on the way to 1.28.0.
Version 1.27.5 introduced fractional credit counters. It converts
existing whole credits once and builds a partial index for request history.
Plan for extra time and disk space. Review existing credit limits before
reopening traffic. The optional external Helm initialization job uses
`docker.io/library/postgres:16-alpine`. Mirror this client if needed.

On 1.27.3 and 1.27.4 you can check for outstanding credit reservations with this
read-only query. Run it against the application database after pausing traffic.

```sql
SELECT r.status, COUNT(DISTINCT r.id) AS pending
FROM api_key_usage_reservations AS r
JOIN api_key_usage_reservation_items AS i ON i.reservation_id = r.id
WHERE r.status IN ('reserved', 'settling') AND i.limit_type = 'credits'
GROUP BY r.status;
```

Proceed when the query returns no rows. If it returns a count, check outstanding
requests and allow the previous version to complete settlement or reclaim stale
reservations. Never delete reservations or bypass the migration check.

After the preflight, return to the [1.28.0 maintenance steps](#upgrading-to-1280).
If you are upgrading from 1.27.3, the database also gains the optional
reasoning mode column introduced in 1.27.4. A schema downgrade across 1.27.5
loses fractional usage. Restoring only the application image is unsafe.
[Credit accounting](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/api-keys.md#credit-limits) · [Credit migration measurements](https://github.com/Lok3rn3t/codexLB-up/blob/v1.27.5/openspec/specs/release-management/releases/1.27.5.md#database-migrations)

## GPT-6.3 Astra

The bundled [Codex 0.180.0 catalog](https://github.com/openai/codex/releases/tag/rust-v0.180.0)
includes `gpt-6.3-astra`. On a cold start, Codex sees 272,000 context tokens
by default, a configurable ceiling of 872,000 and reasoning effort up to
`max`. The compatibility API reports up to 128,000 output tokens. Live
account availability and API key restrictions still apply.

For [Ultra and Persistent](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/client-setup.md#ultra-and-persistent-on-gpt-63-astra), use a compatible Codex client.
On Astra, Ultra uses `xhigh` and can delegate work. Persistent uses the Codex
`disabled` effort sentinel and a client-managed time budget. Check the live model
catalog and reconnect after upgrading, especially if you pin a local catalog.

In [OpenCode](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/docs/client-setup.md#opencode),
select `openai/gpt-6.3-astra-persistent#persistent` to enable the session
instructions. Setting the reasoning effort to `disabled` alone does not enable them.

Reasoning effort and processing speed are separate. `(max, default)` means
maximum reasoning at standard speed. Codex Fast uses `service_tier: "priority"`.
A requested tier can differ from the tier the provider reports. The bundled
catalog advertises Fast for this model and omits Ultrafast.

The following [OpenAI rates](https://developers.openai.com/api/docs/pricing)
are in USD per million tokens as of December 13, 2026.

| Speed | Total input tokens | Uncached input | Cached read | Output |
| --- | ---: | ---: | ---: | ---: |
| Standard | Up to 272,000 | $8 | $0.40 | $40 |
| Fast | Up to 272,000 | $16 | $0.80 | $80 |
| Standard | Over 272,000 | $16 | $0.80 | $60 |
| Fast | Over 272,000 | $32 | $1.60 | $120 |

Count cached reads toward the input threshold. Once exceeded, the higher
rates apply to the whole request. For 1,000 input tokens including 500 cached
reads and 100 output tokens, the estimate is $0.0082 at Standard speed or
$0.0164 at Fast speed. The dashboard estimates USD from recorded tokens.
It does not measure subscription credits or separate API cache-write fees.
Background repair fills missing estimates in retained logs and preserves
existing amounts, including zero. See the [model reference](https://developers.openai.com/api/docs/models/gpt-6.3-astra).

## Upgrading from the original beta.9

The supported source is upstream `codex-lb==1.25.0b9`, whose Docker tag is
`ghcr.io/soju06/codex-lb:1.25.0-beta.9`. The target is
`ghcr.io/lok3rn3t/codexlb-up:1.28.0`. Keep the existing database engine,
data mounts, encryption key, environment, published ports, and Docker networks.
There is no need to export and re-import accounts or create another database.

Keep the same database engine and PostgreSQL major version. All 261 beta.9
migration files are retained unchanged. Three inherited revisions add SCIM
storage, remove the retired subscription-overflow storage, and merge their
revision heads. The fork adds the default-off Prohibit Ultrafast setting, an
optional reasoning mode column, fractional credit storage, a partial index
for request history, two quota reserves, a subscription end date and two
archive retention settings. Version 1.28.0 also adds two per-key switches
and a reset synchronization timestamp. Follow the [maintenance steps](#upgrading-to-1280)
before switching images. Keep the backup if you used the retired overflow fields.

### Single container with SQLite

These Bash commands cover the original upstream Docker quick start: a container
named `codex-lb`, data at `/var/lib/codex-lb`, ports 2455/1455, and network
`codex-lb-net`. If you customized the launch, use your existing ports and networks
and include the same `-e`, `--env-file`, additional mounts, and other runtime
options in both the upgrade and rollback commands. If your data directory or
key lives elsewhere, back up those paths too. Do not replace custom settings
with the examples.

Download the release before stopping the application. Inspect its mounts and
save the container configuration locally; the saved configuration can contain
secrets and must not be shared publicly.

```bash
set -e
docker pull ghcr.io/lok3rn3t/codexlb-up:1.28.0
docker inspect codex-lb --format '{{.Config.Image}}'
docker inspect codex-lb --format '{{range .Mounts}}{{println .Source "->" .Destination}}{{end}}'

umask 077
backup_dir="$(mktemp -d "$PWD/codex-lb-backup.XXXXXX")"
mkdir "$backup_dir/data"
docker inspect codex-lb > "$backup_dir/container.json"
docker inspect codex-lb --format '{{.Image}}' > "$backup_dir/image-id"
docker stop --time 60 codex-lb
docker cp -a codex-lb:/var/lib/codex-lb/. "$backup_dir/data/"
test -s "$backup_dir/data/store.db"
test -s "$backup_dir/data/encryption.key"
printf 'Backup saved to %s\n' "$backup_dir"
```

Keep the stopped original container as a reference. Reuse its volumes with
`--volumes-from`, so the new application receives the actual existing data even
if the volume has a different name. Add your original environment and other
custom options here if applicable.

```bash
docker rename codex-lb codex-lb-upstream-backup
docker run -d --name codex-lb --restart unless-stopped \
  --network codex-lb-net \
  -p 2455:2455 -p 1455:1455 \
  --volumes-from codex-lb-upstream-backup \
  ghcr.io/lok3rn3t/codexlb-up:1.28.0

docker logs --tail 100 codex-lb
curl --fail --retry 30 --retry-delay 2 --retry-all-errors \
  --retry-max-time 120 --max-time 5 http://127.0.0.1:2455/health/ready
docker exec codex-lb python -c 'import app; print(app.__version__)'
```

Then sign in with the existing dashboard credentials and verify your accounts,
API keys, settings, and history. Make a normal client request. Keep the backup
until that verification is complete. Existing client URLs remain the same.
Active streams disconnect during the restart and may need a client retry.

The default entrypoint applies the inherited schema updates before serving.
`CODEX_LB_DATABASE_MIGRATE_ON_STARTUP=false` deliberately prevents that step;
beta.9's older schema then fails startup. If schema changes are prohibited,
keep that setting and the old image until a separate upgrade is approved. Do
not bypass the mismatch with `stamp`, deletion of `store.db`, or a new empty
volume. The documented transition does not require a PostgreSQL upgrade.

### Rollback

After the new image has upgraded the schema, do not simply restart the original
container against that volume. Restore the backup into a **new** volume and
launch the exact original image recorded above. This retains the failed
container and upgraded data for inspection. The example uses the same shell's
`backup_dir`; set it to the printed backup path if you opened a new shell.
Changes made after the backup will not be present in the restored instance.

```bash
docker stop --time 60 codex-lb
docker rename codex-lb codex-lb-upgrade-failed
rollback_volume="codex-lb-rollback-$(date +%Y%m%d%H%M%S)"
docker volume create "$rollback_volume"
docker create --name codex-lb --restart unless-stopped \
  --network codex-lb-net \
  -p 2455:2455 -p 1455:1455 \
  -v "$rollback_volume:/var/lib/codex-lb" \
  "$(cat "$backup_dir/image-id")"
docker cp -a "$backup_dir/data/." codex-lb:/var/lib/codex-lb/
docker start codex-lb
```

For external PostgreSQL, keep the existing `CODEX_LB_DATABASE_URL`, PostgreSQL
server/version, and encryption key. The filesystem backup above does not back
up PostgreSQL: make a consistent database backup before upgrading and restore
that backup for rollback. Do not run the repository's `postgres-upgrade`
profile as part of this image change. The dedicated beta.9 container check uses
SQLite; external database deployments require their own backup and rehearsal.

## Releases and source

GitHub Releases provides the release notes, Python packages, Helm chart, and
checksums. The Docker image and Helm chart are also available from GHCR.
[GitHub Releases](https://github.com/Lok3rn3t/codexLB-up/releases)

The original project and its contributors retain their attribution and MIT
license. Use the installation commands above for this fork.

[Release management specification](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/openspec/specs/release-management/spec.md) · [Deployment updates specification](https://github.com/Lok3rn3t/codexLB-up/blob/v1.28.0/openspec/specs/deployment-updates/spec.md)
