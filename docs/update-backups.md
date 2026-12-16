# Back up data before an update

Configure `backup` in the [operator configuration](examples/updater/operator.json).
The [dashboard](updates.md#restore-a-recovery-point) pairs a data backup with
the running software before a replacement. **Backups include encryption keys.**
Anyone with a complete copy may be able to recover application credentials.

Keep the operator state private, use encrypted storage and preserve an
independent, tested off-host backup. Restrict the state directory to its
owner with mode `0700` and protect the parent directories from replacement.
SHA-256 checks detect accidental changes. Never import an untrusted snapshot.

**Stop every writer before saving or restoring.** Include workers, replicas,
scheduled jobs and direct database clients. A quiet request counter alone
cannot guarantee a consistent snapshot. Allow outstanding credit reservations
to settle through normal application processing. Never edit reservation
statuses to force a backup. Keep traffic closed until the deployment and data
have been verified.

## Single-host SQLite

```json
{
  "mode": "sqlite",
  "data_dir": "/srv/codex/data",
  "data_owner_uid": 10001,
  "config_dir": "/srv/codex/config",
  "database_name": "store.db",
  "key_name": "encryption.key"
}
```

Use absolute, separate directories. Omit `config_dir` if everything required
is under `data_dir`. Both filenames are relative to the data root and default
to the values shown. Check the database, key, archive and configuration paths
actually used by the application. Keep them separate from the updater state,
operator credentials and application software.

- The storage root can be a host directory behind a bind mount or the local
  `Mountpoint` of a named Docker volume. Stop every container using the volume.
  The operator needs permission to create and rename entries inside each root.
- Use trusted parents and reject group or other write access. Nested mounts,
  symlinks, hard links, set-ID files, sockets and special files prevent a
  snapshot. Use dedicated hooks for network volumes, external secrets or
  layouts that require ACLs or extended attributes.
- Without `data_owner_uid`, the updater trusts root and its own UID. Set
  the actual **host UID** of a dedicated application account, including
  user-namespace remapping, to require that UID on the data directory and
  every entry inside it. The separate configuration directory still requires
  root or updater ownership. The updater must be able to preserve ownership
  and file modes.

The snapshot includes both complete trees. The updater consolidates SQLite
WAL data on the copy, checks database integrity and foreign keys, compares
the key with the `runtime_sentinels` fingerprint and decrypts a sample
account token when present. It rejects unsettled reservations, including
`reserved` and `settling`. Keep fingerprint enforcement enabled. A missing
sentinel, mismatched key or incompatible schema blocks installation.

Before restoring, the updater rechecks the snapshot. It stages files inside
each storage root and replaces the entries while preserving the root inode.
This keeps mount targets intact and removes stale files from failed migrations.
Allow space for both copies, the release and a safety snapshot. If power is
lost, keep traffic closed and inspect the journal and any
`.codex-lb-restore-*` directories. The updater refuses to overwrite a previous
interrupted restore. Follow the [manual recovery steps](updates.md#acknowledge-manual-recovery).

## PostgreSQL and external storage

Use trusted, fixed executable paths outside application and backup directories.
Protect the scripts, interpreters, settings and all parent directories. The
dashboard cannot choose commands or arguments.

```json
{
  "mode": "hooks",
  "save_argv": ["/opt/codex-updater/hooks/postgres", "save"],
  "validate_argv": ["/opt/codex-updater/hooks/postgres", "validate"],
  "restore_argv": ["/opt/codex-updater/hooks/postgres", "restore"],
  "timeout_seconds": 600
}
```

The updater appends one absolute directory argument to each command. It runs
the command directly with closed standard input, suppressed output, a minimal
environment and a per-command timeout. Use private local files for credentials.
Every command must return zero only on success.

| Command | Responsibility |
| --- | --- |
| `save` | Write a complete recovery set to the supplied empty directory after all writers stop. Include the application key and any external files. |
| `validate` | Prove that the saved data and key work without changing the snapshot or depending on the live schema. This can run repeatedly, including before maintenance begins. |
| `restore` | Replace the configured data and keys with traffic closed, even if a failed migration left the original database unusable. |

### Example with a dedicated PostgreSQL database

The example uses a single owner role, UTF-8, default database settings, no
custom grants and one file-backed key. The operator must have PostgreSQL
client tools compatible with the server, `psycopg` and `cryptography`.
The database role owns the application database and its objects, has
`CREATEDB` and can connect to the maintenance database `postgres`. Restrict
administrator access to the cluster.

The hook restores a custom-format dump into a fresh trial database. It checks
reservations, the fingerprint and a sample token before promoting the copy.
Adapt it for additional roles, grants, database-specific settings, independent
configuration, archives, object storage or external secrets. A Helm deployment
using a Kubernetes Secret must also capture, verify and restore that Secret.
This file-based example alone cannot do that.

Store the service definition in `/etc/codex-backup/pg_service.conf` and the
password in `/etc/codex-backup/pgpass` with mode `0600`. Use an operator-only
directory. The password entry covers the maintenance, application and trial
databases. For remote servers use certificate verification with
`sslmode=verify-full` and a trusted `sslrootcert`.

```ini
[codex_backup]
host=127.0.0.1
port=5432
user=codex_owner
connect_timeout=5
```

```text
127.0.0.1:5432:*:codex_owner:REPLACE_WITH_A_PRIVATE_PASSWORD
```

Install the executable below as `/opt/codex-updater/hooks/postgres` with mode
`0700`. The example uses a privileged Linux operator and a dedicated
`codex-lb` account. Replace the sample key UID and GID with the actual host
IDs. Give the application account read access to its key and traversal access
to the parent directory. Only the operator should be able to replace files
in that directory. Check the interpreter, database name and client tool paths.

```python
#!/opt/codex-updater/bin/python -I
import hashlib
import os
import stat
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path

import psycopg
from cryptography.fernet import Fernet
from psycopg import sql

BASE = Path("/etc/codex-backup")
TOOLS = Path("/usr/lib/postgresql/16/bin")
LIVE_KEY = Path("/srv/codex-secrets/encryption.key")
KEY_UID = 10001
KEY_GID = 10001
LIVE = "codex_lb"
SERVICE = "codex_backup"
os.umask(0o077)
os.environ.update(PGSERVICEFILE=str(BASE / "pg_service.conf"), PGPASSFILE=str(BASE / "pgpass"))
op, folder = sys.argv[1:]
if op not in ("save", "validate", "restore"):
    raise SystemExit(2)
archive = Path(folder) / "database.dump"
saved_key = Path(folder) / "encryption.key"


def check(ok):
    if not ok:
        raise RuntimeError("Storage precondition failed")


def run(tool, db, *args):
    subprocess.run(
        [str(TOOLS / tool), "--no-password", "--dbname", f"service={SERVICE} dbname={db}", *args],
        check=True,
    )


def key_bytes(path):
    info = path.lstat()
    check(stat.S_ISREG(info.st_mode) and info.st_nlink == 1 and info.st_size <= 1024)
    key = path.read_bytes()
    Fernet(key)
    return key


def inspect_database(db, key):
    with psycopg.connect(service=SERVICE, dbname=db) as conn:
        unresolved = conn.execute(
            "SELECT 1 FROM public.api_key_usage_reservations WHERE status IS NULL "
            "OR status NOT IN ('finalized','released','failed') LIMIT 1"
        ).fetchone()
        check(unresolved is None)
        stored = conn.execute(
            "SELECT value FROM public.runtime_sentinels WHERE name='encryption_key_fingerprint'"
        ).fetchone()
        check(stored == ("sha256:" + hashlib.sha256(key).hexdigest(),))
        row = conn.execute("SELECT access_token_encrypted FROM public.accounts LIMIT 1").fetchone()
        if row:
            Fernet(key).decrypt(bytes(row[0]))


def main(admin):
    if op in ("save", "restore"):
        check(admin.execute("SELECT 1 FROM pg_stat_activity WHERE datname=%s LIMIT 1", (LIVE,)).fetchone() is None)
    if op == "save":
        key = key_bytes(LIVE_KEY)
        inspect_database(LIVE, key)
        saved_key.write_bytes(key)
        run("pg_dump", LIVE, "--format=custom", "--file", str(archive))
        return
    key = key_bytes(saved_key)
    scratch = "codex_trial_" + uuid.uuid4().hex
    previous = "codex_offline_" + uuid.uuid4().hex
    trial = sql.Identifier(scratch)
    live = sql.Identifier(LIVE)
    old = sql.Identifier(previous)
    admin.execute(sql.SQL("CREATE DATABASE {} TEMPLATE template0").format(trial))
    promoted = False
    try:
        run("pg_restore", scratch, "--exit-on-error", "--single-transaction", "--no-owner", "--no-acl", str(archive))
        inspect_database(scratch, key)
        if op == "restore":
            with tempfile.TemporaryDirectory(dir=LIVE_KEY.parent) as private:
                new_key = Path(private) / "encryption.key"
                with new_key.open("xb") as staged:
                    staged.write(key)
                    staged.flush()
                    os.fchown(staged.fileno(), KEY_UID, KEY_GID)
                    os.fchmod(staged.fileno(), 0o600)
                    os.fsync(staged.fileno())
                with admin.transaction():
                    admin.execute(sql.SQL("ALTER DATABASE {} RENAME TO {}").format(live, old))
                    admin.execute(sql.SQL("ALTER DATABASE {} ALLOW_CONNECTIONS false").format(old))
                    admin.execute(sql.SQL("ALTER DATABASE {} RENAME TO {}").format(trial, live))
                promoted = True
                os.replace(new_key, LIVE_KEY)
                directory = os.open(LIVE_KEY.parent, os.O_RDONLY | os.O_DIRECTORY)
                try:
                    os.fsync(directory)
                finally:
                    os.close(directory)
    finally:
        if not promoted:
            admin.execute(sql.SQL("DROP DATABASE {}").format(trial))


with psycopg.connect(service=SERVICE, dbname="postgres", autocommit=True) as control:
    main(control)
```

Successful validation drops the `codex_trial_*` database. Restoration promotes
the verified copy and disables connections to the displaced `codex_offline_*`
database. Preserve that database until the replacement and an independent
backup have been verified. Its cleanup belongs to the database administrator.
The updater's local retention limits cannot reclaim database-server storage.

Database promotion and key replacement cannot share a transaction. A power
loss, timeout or error could leave a trial database, an offline database or
a mismatched key. Keep traffic closed. Verify which database is active,
reconcile its key fingerprint and remove only confirmed temporary resources.
Rehearse the entire procedure on an isolated deployment before enabling it.

[Deployment updates specification](https://github.com/Lok3rn3t/codexLB-up/blob/codexLB-up/openspec/specs/deployment-updates/spec.md)
