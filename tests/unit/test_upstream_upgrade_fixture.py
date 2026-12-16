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
    return _table_digest(
        db.execute("SELECT * FROM accounts ORDER BY id"),
        table="accounts",
        version=SOURCE_VERSION if source else "1.27.5",
    )


@pytest.mark.parametrize(
    "mutation",
    ["UPDATE accounts SET alias = 'changed' WHERE id = 2", "DELETE FROM accounts WHERE id = 2"],
)
def test_upgrade_snapshot_checks_null_ceiling_and_preserves_original_accounts(mutation: str) -> None:
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE accounts (id INTEGER PRIMARY KEY, alias TEXT)")
        db.execute("INSERT INTO accounts VALUES (1, 'first'), (2, 'second')")
        original = _accounts(db, source=True)
        with pytest.raises(AssertionError, match="Missing accounts.quota_limit_percent"):
            _accounts(db)
        db.execute("ALTER TABLE accounts ADD COLUMN quota_limit_percent FLOAT")
        assert _accounts(db) == original
        db.execute("UPDATE accounts SET quota_limit_percent = 90 WHERE id = 1")
        with pytest.raises(AssertionError, match="Historical account quota ceilings"):
            _accounts(db)
        db.execute("UPDATE accounts SET quota_limit_percent = NULL WHERE id = 1")
        db.execute(mutation)
        assert _accounts(db) != original
