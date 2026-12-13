from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.db.migrate import _build_alembic_config, check_schema_drift, run_upgrade

pytestmark = pytest.mark.integration
_PARENT = "20260918_000000_merge_scim_and_overflow_heads"
_REVISION = "20261213_000000_add_dashboard_prohibit_ultrafast_mode"


def test_ultrafast_mode_migration_preserves_fast_mode(tmp_path: Path) -> None:
    path = tmp_path / "tiers.db"
    url = f"sqlite+aiosqlite:///{path}"
    run_upgrade(url, _PARENT, bootstrap_legacy=False)
    engine = create_engine(f"sqlite:///{path}")
    try:
        with engine.begin() as conn:
            conn.execute(text("UPDATE dashboard_settings SET prohibit_fast_mode = true WHERE id = 1"))
            before = dict(conn.execute(text("SELECT * FROM dashboard_settings")).mappings().one())
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.begin() as conn:
            after = dict(conn.execute(text("SELECT * FROM dashboard_settings")).mappings().one())
            assert after.pop("prohibit_ultrafast_mode") == 0
            assert after == before
            conn.execute(text("UPDATE dashboard_settings SET prohibit_ultrafast_mode = true"))
        # A legacy bootstrap may have created the column from the current ORM.
        command.stamp(_build_alembic_config(url), _PARENT)
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT prohibit_ultrafast_mode FROM dashboard_settings")) == 1
        command.downgrade(_build_alembic_config(url), _PARENT)
        with engine.connect() as conn:
            assert "prohibit_ultrafast_mode" not in {
                col["name"] for col in inspect(conn).get_columns("dashboard_settings")
            }
            assert dict(conn.execute(text("SELECT * FROM dashboard_settings")).mappings().one()) == before
        run_upgrade(url, "head", bootstrap_legacy=False)
        assert check_schema_drift(url) == ()
    finally:
        engine.dispose()
