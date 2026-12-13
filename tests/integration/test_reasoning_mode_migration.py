from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.db.migrate import _build_alembic_config, check_schema_drift, run_upgrade

pytestmark = pytest.mark.integration
_PARENT = "20261213_000000_add_dashboard_prohibit_ultrafast_mode"
_REVISION = "20261213_010000_add_request_log_reasoning_mode"


def test_request_log_mode_upgrade_keeps_existing_wire_effort(tmp_path: Path) -> None:
    path = tmp_path / "modes.db"
    url = f"sqlite+aiosqlite:///{path}"
    run_upgrade(url, _PARENT, bootstrap_legacy=False)
    engine = create_engine(f"sqlite:///{path}")
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO request_logs (request_id, model, status, reasoning_effort, cost_usd, service_tier) "
                    "VALUES ('legacy', 'gpt-6.3-astra', 'success', 'xhigh', 0.5, 'default')"
                )
            )
            before = dict(conn.execute(text("SELECT * FROM request_logs")).mappings().one())
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.begin() as conn:
            after = dict(conn.execute(text("SELECT * FROM request_logs")).mappings().one())
            assert after.pop("reasoning_mode") is None
            assert after == before
            conn.execute(text("UPDATE request_logs SET reasoning_mode = 'ultra'"))
        command.stamp(_build_alembic_config(url), _PARENT)
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.connect() as conn:
            assert conn.scalar(text("SELECT reasoning_mode FROM request_logs")) == "ultra"
        command.downgrade(_build_alembic_config(url), _PARENT)
        with engine.connect() as conn:
            assert "reasoning_mode" not in {col["name"] for col in inspect(conn).get_columns("request_logs")}
            assert dict(conn.execute(text("SELECT * FROM request_logs")).mappings().one()) == before
        run_upgrade(url, "head", bootstrap_legacy=False)
        assert check_schema_drift(url) == ()
    finally:
        engine.dispose()
