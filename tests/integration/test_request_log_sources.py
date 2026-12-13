from __future__ import annotations

from datetime import timedelta
from pathlib import Path

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.core.auth.dashboard_access import Permission
from app.core.utils.time import utcnow
from app.db.migrate import _build_alembic_config, check_schema_drift, run_upgrade
from app.db.migration_url import to_sync_database_url
from app.db.models import ApiKey, ModelSource
from app.db.session import SessionLocal
from app.modules.request_logs import repository
from app.modules.request_logs.repository import RequestLogsRepository
from tests.integration.test_dashboard_permission_gates import (
    _assert_permission_required,
    _principal_without,
    _use_principal,
)
from tests.integration.test_request_logs_filters import _make_account

pytestmark = pytest.mark.integration
_LOGS = "/api/request-logs"
_OPTIONS = f"{_LOGS}/options"
_POOL = "subscription_pool"


async def _seed():
    now = utcnow()
    async with SessionLocal() as session:
        session.add_all(
            [
                ModelSource(
                    id="src_a", name="Current", base_url="https://private.invalid", api_key_encrypted=b"private"
                ),
                ModelSource(id="src_b", name="Current", base_url="https://other.invalid", is_enabled=False),
                ModelSource(id="src_empty", name="No history", base_url="https://empty.invalid"),
                ApiKey(id="k1", name="First", key_hash="hash-a", key_prefix="first"),
                ApiKey(id="k2", name="Second", key_hash="hash-b", key_prefix="second"),
                _make_account("acct", "example@example.org"),
            ]
        )
        await session.commit()
        rows = [
            ("pool", None, "k1", "shared", "priority", "success"),
            ("unrouted", None, "k1", "pool-only", None, "error"),
            ("first", "src_a", "k1", "shared", "default", "success"),
            ("second", "src_a", "k2", "external", None, "error"),
            ("third", "src_b", "k1", "shared", "default", "success"),
            ("retired", "src_old", "k2", "retired", "priority", "success"),
            ("hidden", "src_hidden", "k1", "hidden", "priority", "success"),
        ]
        for index, (name, source, key, model, actual, status) in enumerate(rows):
            row = await RequestLogsRepository(session).add_log(
                account_id="acct" if name == "pool" else None,
                request_id=name,
                api_key_id=key,
                model_source_id=source,
                model_source_kind="openai_compatible" if source else None,
                model=model,
                input_tokens=10,
                output_tokens=4,
                status=status,
                error_code="rate_limit_exceeded" if status == "error" else None,
                requested_at=now - timedelta(seconds=index),
                latency_ms=140,
                requested_service_tier="priority",
                actual_service_tier=actual,
                cost_usd=0.25,
                conversation_id="test",
            )
            if name == "hidden":
                row.deleted_at = now
                await session.commit()
    return now


@pytest.mark.asyncio
async def test_source_filter_reaches_counts_pagination_tiers_and_conversation_cost(async_client, db_setup, monkeypatch):
    await _seed()
    monkeypatch.setattr(repository, "_COUNT_CACHE_TTL_SECONDS", 60)
    monkeypatch.setattr(repository, "_recent_count_cache", {})

    async def logs(**params):
        result = await async_client.get(_LOGS, params=params)
        assert result.status_code == 200
        return result.json()

    assert (await logs())["total"] == 6
    assert (await logs(upstream=[" ", "src_a", " src_a "]))["total"] == 2
    assert (await logs(upstream="src_b"))["total"] == 1
    assert (await logs(upstream="src_hidden"))["total"] == 0
    assert (await logs(upstream="Current"))["total"] == 0
    assert (await logs(upstream="src_%"))["total"] == 0
    assert (await logs(upstream="src_a", tierStatus="different"))["total"] == 1
    assert (await logs(upstream="src_a", status="rate_limit"))["total"] == 1
    assert (await logs(upstream="src_a", apiKeyId="k2", model="shared"))["total"] == 0
    assert (await logs(upstream="src_old", timeframe="24h"))["total"] == 1
    assert (await logs(upstream="src_a", timeframe="24h"))["total"] == 2
    pool = await logs(upstream=_POOL)
    assert [row["requestId"] for row in pool["requests"]] == ["pool", "unrouted"]
    for offset, expected in enumerate(("pool", "unrouted", "first", "second")):
        page = await logs(upstream=["src_a", _POOL], limit=1, offset=offset)
        assert page["total"] == 4
        assert page["requests"][0]["requestId"] == expected
        assert page["hasMore"] == (offset < 3)
    conversation = await logs(upstream=["src_a", "src_b"], conversation_id="test", limit=1)
    assert conversation["conversation"] == {"requestCount": 3, "aggregatedCostUsd": 0.75}


@pytest.mark.asyncio
async def test_source_choices_are_visible_history_only_and_ignore_their_own_selection(async_client, db_setup):
    now = await _seed()

    async def options(**params):
        response = await async_client.get(_OPTIONS, params=params)
        assert response.status_code == 200
        assert "private" not in response.text
        return response.json()

    all_options = await options()
    assert all_options == await options(since=(now - timedelta(days=1)).isoformat())
    filtered = await options(upstream="src_a")
    assert {item["model"] for item in filtered["modelOptions"]} == {"shared", "external"}
    assert filtered["accountIds"] == []
    assert filtered["statuses"] == ["ok", "rate_limit"]
    assert (
        filtered["upstreams"]
        == all_options["upstreams"]
        == [
            {"id": _POOL, "displayName": None, "modelSourceKind": None, "isDeleted": False},
            {"id": "src_a", "displayName": "Current", "modelSourceKind": "openai_compatible", "isDeleted": False},
            {"id": "src_b", "displayName": "Current", "modelSourceKind": "openai_compatible", "isDeleted": False},
            {"id": "src_old", "displayName": None, "modelSourceKind": None, "isDeleted": True},
        ]
    )
    facets = await options(upstream="src_b", apiKeyId="k2")
    assert [item["id"] for item in facets["apiKeys"]] == ["k1"]
    assert [item["id"] for item in facets["upstreams"]] == ["src_a", "src_old"]
    for params, expected in [
        ({"accountId": "acct"}, [_POOL]),
        ({"tierStatus": "different"}, ["src_a", "src_b"]),
        ({"modelOption": "external:::"}, ["src_a"]),
        ({"status": "rate_limit"}, [_POOL, "src_a"]),
        ({"status": "ok", "tierStatus": "unconfirmed"}, []),
        ({"since": (now + timedelta(seconds=1)).isoformat()}, []),
        ({"until": (now - timedelta(seconds=5)).isoformat()}, ["src_old"]),
    ]:
        assert [item["id"] for item in (await options(**params))["upstreams"]] == expected


@pytest.mark.asyncio
async def test_source_inventory_and_filter_require_operations_permission(
    async_client, app_instance, db_setup, monkeypatch
):
    await _seed()
    _use_principal(app_instance, monkeypatch, _principal_without(Permission.OPS_WRITE, Permission.SECURITY_WRITE))
    options = await async_client.get(_OPTIONS)
    assert options.json()["upstreams"] == [] and "Current" not in options.text
    for path in (_LOGS, _OPTIONS):
        _assert_permission_required(await async_client.get(path, params={"upstream": "src_a"}), Permission.OPS_WRITE)


def test_visible_source_index_upgrade_replay_drift_and_downgrade(tmp_path: Path):
    _exercise_source_index(f"sqlite+aiosqlite:///{tmp_path / 'source-index.db'}")


def _exercise_source_index(url: str) -> None:
    parent = "20261213_020000_scale_api_key_credit_counters"
    revision = "20261213_030000_index_visible_request_sources"
    name = "idx_logs_live_model_source"
    config = _build_alembic_config(url)
    run_upgrade(url, parent, bootstrap_legacy=False)
    engine = create_engine(to_sync_database_url(url))
    try:
        with engine.begin() as connection:
            connection.execute(
                text(
                    "INSERT INTO request_logs (request_id, requested_at, model, status, model_source_id) "
                    "VALUES ('sample', CURRENT_TIMESTAMP, 'model', 'success', 'src_old')"
                )
            )
        run_upgrade(url, revision, bootstrap_legacy=False)
        command.stamp(config, parent)
        run_upgrade(url, "head", bootstrap_legacy=False)
        assert check_schema_drift(url) == ()
        indexes = {item["name"]: item for item in inspect(engine).get_indexes("request_logs")}
        assert indexes[name]["column_names"] == ["model_source_id", "status"]
        assert "deleted_at IS NULL" in str(indexes[name]["dialect_options"][f"{engine.dialect.name}_where"])
        command.downgrade(config, parent)
        assert name not in {item["name"] for item in inspect(engine).get_indexes("request_logs")}
        with engine.connect() as connection:
            assert connection.execute(text("SELECT model_source_id FROM request_logs")).scalar_one() == "src_old"
        run_upgrade(url, "head", bootstrap_legacy=False)
        with engine.begin() as connection:
            connection.execute(text(f"DROP INDEX {name}"))
        assert any(name in entry for entry in check_schema_drift(url))
    finally:
        engine.dispose()
