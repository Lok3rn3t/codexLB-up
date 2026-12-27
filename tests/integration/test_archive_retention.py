from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from alembic import command
from sqlalchemy import create_engine, inspect, text

from app.core import conversation_archive
from app.core.config.settings_cache import get_settings_cache
from app.core.retention.job import run_archive_retention_pass
from app.db.migrate import _build_alembic_config, check_schema_drift, run_upgrade

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_live_archive_policy_applies_to_existing_files_without_recording(async_client, monkeypatch, tmp_path):
    environment = SimpleNamespace(conversation_archive_dir=tmp_path, conversation_archive_enabled=False)
    monkeypatch.setattr(conversation_archive, "get_settings", lambda: environment)
    settings = (await async_client.get("/api/settings")).json()
    assert settings["conversationArchiveEnabled"] is False
    assert settings["conversationArchiveRetentionDays"] == 14 and settings["conversationArchiveMaxMib"] == 0
    assert settings["provenance"]["conversation_archive_retention_days"] == {
        "source": "default",
        "default": 14,
        "envValue": None,
    }

    old = tmp_path / "2020-01-01T05.jsonl.gz"
    recent = tmp_path / (datetime.now(UTC) - timedelta(days=3)).strftime("%Y-%m-%dT%H.jsonl")
    old.write_bytes(b"older")
    recent.write_bytes(b"recent")
    preview = await async_client.get("/api/conversation-archive/retention-preview?days=14&maxMib=0")
    assert preview.status_code == 200
    assert preview.json() == {"totalFiles": 2, "totalBytes": 11, "removedFiles": 1, "removedBytes": 5, "errors": 0}
    assert old.exists() and recent.exists()
    await run_archive_retention_pass()
    assert not old.exists() and recent.exists()

    paused = await async_client.put("/api/settings", json={"conversationArchiveRetentionDays": 0})
    assert paused.status_code == 200
    old.write_bytes(b"restored")
    other = await async_client.put("/api/settings", json={"conversationArchiveEnabled": False})
    assert other.json()["conversationArchiveRetentionDays"] == 0
    await run_archive_retention_pass()
    assert old.exists()
    size_only = await async_client.put("/api/settings", json={"conversationArchiveMaxMib": 1})
    assert size_only.json()["provenance"]["conversation_archive_max_mib"]["source"] == "dashboard"
    recent.write_bytes(b"x" * 1048576)
    await run_archive_retention_pass()
    assert not old.exists() and recent.exists()
    enabled = await async_client.put(
        "/api/settings", json={"conversationArchiveRetentionDays": 1, "conversationArchiveMaxMib": None}
    )
    assert enabled.json()["conversationArchiveMaxMib"] == 0
    assert enabled.json()["conversationArchiveEnabled"] is False
    assert enabled.json()["requestLogRetentionDays"] == settings["requestLogRetentionDays"]
    await run_archive_retention_pass()
    assert not recent.exists()
    restored = await async_client.put("/api/settings", json={"conversationArchiveRetentionDays": None})
    assert restored.json()["conversationArchiveRetentionDays"] == 14
    assert (await get_settings_cache().get()).conversation_archive_retention_days is None


@pytest.mark.asyncio
async def test_invalid_archive_updates_are_atomic(async_client):
    for days, maximum in [(-1, 0), (3651, 0), (True, 0), (1.5, 0), (7, -1), (7, 1048577), (7, "20")]:
        result = await async_client.put(
            "/api/settings", json={"conversationArchiveRetentionDays": days, "conversationArchiveMaxMib": maximum}
        )
        assert result.status_code == 422
    settings = (await async_client.get("/api/settings")).json()
    assert settings["conversationArchiveRetentionDays"] == 14 and settings["conversationArchiveMaxMib"] == 0


def test_archive_limits_migration_preserves_settings_and_files(tmp_path):
    path = tmp_path / "archive.db"
    url = f"sqlite+aiosqlite:///{path}"
    parent = "20261216_000000_add_account_reserves_and_expiry"
    revision = "20261227_000000_add_conversation_archive_retention"
    run_upgrade(url, parent, bootstrap_legacy=False)
    archive = tmp_path / "conversation-archive"
    archive.mkdir()
    original = archive / "2020-01-01.jsonl"
    original.write_bytes(b"kept")
    engine = create_engine(f"sqlite:///{path}")
    try:
        with engine.begin() as conn:
            conn.execute(text("UPDATE dashboard_settings SET conversation_archive_enabled = 1 WHERE id = 1"))
            before = dict(conn.execute(text("SELECT * FROM dashboard_settings")).mappings().one())
            assert before["conversation_archive_enabled"] == 1
        run_upgrade(url, revision, bootstrap_legacy=False)
        with engine.connect() as conn:
            after = dict(conn.execute(text("SELECT * FROM dashboard_settings")).mappings().one())
            assert after.pop("conversation_archive_retention_days") is None
            assert after.pop("conversation_archive_max_mib") is None
            assert before == after
        command.downgrade(_build_alembic_config(url), parent)
        assert {c["name"] for c in inspect(engine).get_columns("dashboard_settings")} == set(before)
        run_upgrade(url, "head", bootstrap_legacy=False)
        assert check_schema_drift(url) == ()
        assert original.read_bytes() == b"kept"
    finally:
        engine.dispose()
