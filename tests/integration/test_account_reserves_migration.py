from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine, text

from app.db.migrate import _build_alembic_config, check_schema_drift, run_upgrade

pytestmark = pytest.mark.integration
_PARENT = "20261213_030000_index_visible_request_sources"
_REVISION = "20261216_000000_add_account_reserves_and_expiry"


def test_account_preferences_migrate_without_replacing_account(tmp_path: Path) -> None:
    path = tmp_path / "account-preferences.db"
    url = f"sqlite+aiosqlite:///{path}"
    run_upgrade(url, _PARENT, bootstrap_legacy=False)
    engine = create_engine(f"sqlite:///{path}")
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO accounts (id, email, plan_type, access_token_encrypted, refresh_token_encrypted, "
                    "id_token_encrypted, last_refresh, status, codex_installation_id) VALUES "
                    "('protected', 'local@example.invalid', 'plus', X'0102', X'0304', X'0506', "
                    "'2026-12-15 00:00:00', 'active', 'example-installation')"
                )
            )
            before = dict(conn.execute(text("SELECT * FROM accounts")).mappings().one())
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.begin() as conn:
            after = dict(conn.execute(text("SELECT * FROM accounts")).mappings().one())
            assert after.pop("subscription_expires_on") is None
            assert after.pop("reserve_primary_percent") == after.pop("reserve_secondary_percent") == 0
            assert after == before
            conn.execute(
                text("UPDATE accounts SET reserve_secondary_percent = 15, subscription_expires_on = '2027-02-28'")
            )
        command.stamp(_build_alembic_config(url), _PARENT)
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.connect() as conn:
            assert conn.execute(
                text("SELECT reserve_secondary_percent, subscription_expires_on FROM accounts")
            ).one() == (
                15,
                "2027-02-28",
            )
        command.downgrade(_build_alembic_config(url), _PARENT)
        with engine.connect() as conn:
            assert dict(conn.execute(text("SELECT * FROM accounts")).mappings().one()) == before
        run_upgrade(url, "head", bootstrap_legacy=False)
        assert check_schema_drift(url) == ()
    finally:
        engine.dispose()
