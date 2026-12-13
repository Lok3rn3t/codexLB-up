from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine, text

from app.db.migrate import _build_alembic_config, check_schema_drift, run_upgrade
from app.db.migration_url import to_sync_database_url

pytestmark = pytest.mark.integration
_PARENT = "20261213_010000_add_request_log_reasoning_mode"
_REVISION = "20261213_020000_scale_api_key_credit_counters"
_SCALE = 100_000_000


def test_credit_counter_upgrade_requires_drained_writers_and_scales_once(tmp_path: Path) -> None:
    _exercise_upgrade(f"sqlite+aiosqlite:///{tmp_path / 'credits.db'}")


def _exercise_upgrade(url: str) -> None:
    run_upgrade(url, _PARENT, bootstrap_legacy=False)
    engine = create_engine(to_sync_database_url(url))
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO api_keys (id, name, key_hash, key_prefix, is_active) "
                    "VALUES ('k', 'test', 'test', 'test', true)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO api_key_limits "
                    "(id, api_key_id, limit_type, limit_window, max_value, current_value, reset_at) "
                    "VALUES (1, 'k', 'credits', 'daily', 10, 2, CURRENT_TIMESTAMP), "
                    "(2, 'k', 'total_tokens', 'daily', 100, 7, CURRENT_TIMESTAMP)"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO api_key_usage_reservations (id, api_key_id, model, status) "
                    "VALUES ('r', 'k', 'gpt-6.3-astra', 'reserved')"
                )
            )
            conn.execute(
                text(
                    "INSERT INTO api_key_usage_reservation_items "
                    "(reservation_id, limit_id, limit_type, reserved_delta, actual_delta, expected_reset_at) "
                    "VALUES ('r', 1, 'credits', 3, NULL, CURRENT_TIMESTAMP), "
                    "('r', 2, 'total_tokens', 9, 7, CURRENT_TIMESTAMP)"
                )
            )
        for status in ("reserved", "settling"):
            with engine.begin() as conn:
                conn.execute(text("UPDATE api_key_usage_reservations SET status = :status"), {"status": status})
            with pytest.raises(RuntimeError, match="pending API-key credit"):
                run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.begin() as conn:
            conn.execute(text("UPDATE api_key_usage_reservations SET status = 'finalized'"))
            conn.execute(
                text("UPDATE api_key_usage_reservation_items SET actual_delta = 92233720369 WHERE limit_id = 1")
            )
        with pytest.raises(RuntimeError, match="storage range"):
            run_upgrade(url, _REVISION, bootstrap_legacy=False)
        limits = text("SELECT max_value, current_value FROM api_key_limits ORDER BY id")
        items = text("SELECT reserved_delta, actual_delta FROM api_key_usage_reservation_items ORDER BY limit_id")
        with engine.begin() as conn:
            assert conn.execute(limits).all() == [(10, 2), (100, 7)]
            conn.execute(text("UPDATE api_key_usage_reservation_items SET actual_delta = 2 WHERE limit_id = 1"))
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.begin() as conn:
            assert conn.execute(limits).all() == [(10 * _SCALE, 2 * _SCALE), (100, 7)]
            assert conn.execute(items).all() == [(3 * _SCALE, 2 * _SCALE), (9, 7)]
            assert conn.execute(text("SELECT credit_service_tier FROM api_key_usage_reservations")).one() == (None,)
            conn.execute(text("UPDATE api_key_limits SET current_value = 299999999 WHERE id = 1"))
        command.stamp(_build_alembic_config(url), _PARENT)
        run_upgrade(url, _REVISION, bootstrap_legacy=False)
        with engine.connect() as conn:
            assert conn.execute(limits).all() == [(10 * _SCALE, 299999999), (100, 7)]
        command.downgrade(_build_alembic_config(url), _PARENT)
        with engine.connect() as conn:
            assert conn.execute(limits).all() == [(10, 2), (100, 7)]
            assert conn.execute(items).all() == [(3, 2), (9, 7)]
        run_upgrade(url, "head", bootstrap_legacy=False)
        assert check_schema_drift(url) == ()
    finally:
        engine.dispose()
