import sqlite3
from contextlib import closing

import pytest

from scripts.upstream_upgrade_fixture import SOURCE_VERSION, _table_digest


def _history(db: sqlite3.Connection, *, source: bool = False) -> str:
    cursor = db.execute("SELECT * FROM request_logs ORDER BY id")
    return _table_digest(cursor, table="request_logs", version=SOURCE_VERSION if source else "1.27.4")


def _seed_history(db: sqlite3.Connection) -> str:
    db.execute("CREATE TABLE request_logs (id INTEGER PRIMARY KEY, reasoning_effort TEXT, cost_usd REAL)")
    db.execute("INSERT INTO request_logs VALUES (1, 'xhigh', 0.125), (2, 'max', 0.25)")
    return _history(db, source=True)


def test_upgrade_snapshot_checks_the_null_mode_and_all_original_fields() -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        original = _seed_history(db)
        with pytest.raises(AssertionError, match="Missing request_logs.reasoning_mode"):
            _history(db)
        db.execute("ALTER TABLE request_logs ADD COLUMN reasoning_mode VARCHAR(16)")
        assert _history(db) == original
        db.execute("UPDATE request_logs SET reasoning_mode = 'ultra' WHERE id = 2")
        with pytest.raises(AssertionError, match="Historical reasoning mode"):
            _history(db)


@pytest.mark.parametrize(
    "mutation",
    [
        "UPDATE request_logs SET cost_usd = 0.5 WHERE id = 2",
        "UPDATE request_logs SET reasoning_effort = 'xhigh' WHERE id = 2",
        "DELETE FROM request_logs WHERE id = 2",
        "ALTER TABLE request_logs RENAME COLUMN cost_usd TO amount",
        "ALTER TABLE request_logs ADD COLUMN other TEXT",
    ],
)
def test_upgrade_snapshot_detects_changes_outside_the_mode(mutation: str) -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        original = _seed_history(db)
        db.execute("ALTER TABLE request_logs ADD COLUMN reasoning_mode VARCHAR(16)")
        db.execute(mutation)
        assert _history(db) != original


def _accounts(db: sqlite3.Connection, *, source: bool = False) -> str:
    cursor = db.execute("SELECT * FROM accounts ORDER BY id")
    return _table_digest(cursor, table="accounts", version=SOURCE_VERSION if source else "1.27.5")


def _seed_accounts(db: sqlite3.Connection) -> str:
    db.execute("CREATE TABLE accounts (id TEXT PRIMARY KEY, status TEXT, access_token_encrypted BLOB)")
    db.execute("INSERT INTO accounts VALUES ('a', 'paused', X'0102'), ('b', 'active', X'0304')")
    original = _accounts(db, source=True)
    db.execute("ALTER TABLE accounts ADD COLUMN subscription_expires_on DATE")
    db.execute("ALTER TABLE accounts ADD COLUMN reserve_primary_percent INTEGER NOT NULL DEFAULT 0")
    db.execute("ALTER TABLE accounts ADD COLUMN reserve_secondary_percent INTEGER NOT NULL DEFAULT 0")
    return original


@pytest.mark.parametrize(
    ("column", "value"),
    [("subscription_expires_on", "2027-01-01"), ("reserve_primary_percent", 10), ("reserve_secondary_percent", 15)],
)
def test_upgrade_snapshot_requires_each_account_default_on_every_row(column: str, value: str | int) -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        original = _seed_accounts(db)
        assert _accounts(db) == original
        db.execute(f"UPDATE accounts SET {column} = ? WHERE id = 'b'", (value,))
        with pytest.raises(AssertionError, match=f"accounts.{column}"):
            _accounts(db)
        db.execute(f"ALTER TABLE accounts DROP COLUMN {column}")
        with pytest.raises(AssertionError, match=f"Missing accounts.{column}"):
            _accounts(db)


@pytest.mark.parametrize(
    "mutation",
    [
        "UPDATE accounts SET status = 'active' WHERE id = 'a'",
        "UPDATE accounts SET access_token_encrypted = X'00' WHERE id = 'b'",
        "DELETE FROM accounts WHERE id = 'a'",
        "ALTER TABLE accounts RENAME COLUMN status TO state",
        "ALTER TABLE accounts ADD COLUMN other TEXT",
    ],
)
def test_upgrade_snapshot_preserves_original_account_columns_and_values(mutation: str) -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        original = _seed_accounts(db)
        db.execute(mutation)
        assert _accounts(db) != original


def _api_keys(db: sqlite3.Connection, *, source: bool = False) -> str:
    cursor = db.execute("SELECT * FROM api_keys ORDER BY id")
    return _table_digest(cursor, table="api_keys", version=SOURCE_VERSION if source else "1.27.13")


def _seed_api_keys(db: sqlite3.Connection) -> str:
    db.execute("CREATE TABLE api_keys (id TEXT PRIMARY KEY, key_hash TEXT, is_active BOOLEAN)")
    db.execute("INSERT INTO api_keys VALUES ('a', 'hash-a', 1), ('b', 'hash-b', 0)")
    return _api_keys(db, source=True)


@pytest.mark.parametrize(
    ("column", "other"),
    [
        ("sync_account_limit_resets", "conversation_archive_enabled"),
        ("conversation_archive_enabled", "sync_account_limit_resets"),
    ],
)
def test_upgrade_snapshot_requires_both_key_policies_to_start_disabled(column: str, other: str) -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        original = _seed_api_keys(db)
        db.execute(f"ALTER TABLE api_keys ADD COLUMN {other} BOOLEAN NOT NULL DEFAULT 0")
        with pytest.raises(AssertionError, match=f"Missing api_keys.{column}"):
            _api_keys(db)
        db.execute(f"ALTER TABLE api_keys ADD COLUMN {column} BOOLEAN NOT NULL DEFAULT 0")
        assert _api_keys(db) == original
        db.execute(f"UPDATE api_keys SET {column} = 1 WHERE id = 'b'")
        with pytest.raises(AssertionError, match=f"Unexpected api_keys.{column}"):
            _api_keys(db)


@pytest.mark.parametrize(
    "mutation",
    [
        "UPDATE api_keys SET key_hash = 'changed' WHERE id = 'a'",
        "UPDATE api_keys SET is_active = 0 WHERE id = 'a'",
        "DELETE FROM api_keys WHERE id = 'b'",
        "ALTER TABLE api_keys RENAME COLUMN is_active TO active",
        "ALTER TABLE api_keys ADD COLUMN other TEXT",
    ],
)
def test_upgrade_snapshot_preserves_original_key_columns_and_values(mutation: str) -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        original = _seed_api_keys(db)
        db.execute("ALTER TABLE api_keys ADD COLUMN conversation_archive_enabled BOOLEAN NOT NULL DEFAULT 0")
        db.execute("ALTER TABLE api_keys ADD COLUMN sync_account_limit_resets BOOLEAN NOT NULL DEFAULT 0")
        db.execute(mutation)
        assert _api_keys(db) != original
