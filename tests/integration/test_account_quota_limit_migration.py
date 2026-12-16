from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.db.migrate import _build_alembic_config, run_upgrade

pytestmark = pytest.mark.integration
_PARENT = "20261213_030000_index_visible_request_sources"
_REVISION = "20261216_010000_add_account_quota_limit"


def test_account_quota_limit_migration_preserves_historical_rows(tmp_path: Path) -> None:
    path = tmp_path / "account-quota-limit.db"
    url = f"sqlite+aiosqlite:///{path.as_posix()}"
    run_upgrade(url, _PARENT, bootstrap_legacy=False)
    engine = create_engine(f"sqlite:///{path.as_posix()}")
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO accounts (id, email, plan_type, access_token_encrypted, refresh_token_encrypted, "
                    "id_token_encrypted, last_refresh, status, codex_installation_id) "
                    "VALUES ('historical', 'historical@example.com', 'plus', '', '', '', "
                    "CURRENT_TIMESTAMP, 'active', 'a')"
                )
            )
            before = dict(conn.execute(text("SELECT * FROM accounts")).mappings().one())
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.begin() as conn:
            after = dict(conn.execute(text("SELECT * FROM accounts")).mappings().one())
            assert after.pop("quota_limit_percent") is None
            assert after == before
            conn.execute(text("UPDATE accounts SET quota_limit_percent = 55.5"))
        command.stamp(_build_alembic_config(url), _PARENT)
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT quota_limit_percent FROM accounts")) == 55.5
        command.downgrade(_build_alembic_config(url), _PARENT)
        with engine.connect() as conn:
            assert "quota_limit_percent" not in {column["name"] for column in inspect(conn).get_columns("accounts")}
            assert dict(conn.execute(text("SELECT * FROM accounts")).mappings().one()) == before
    finally:
        engine.dispose()
