from __future__ import annotations

from unittest.mock import AsyncMock, Mock

import pytest

from app.core.config.settings import get_settings
from app.db.models import DashboardSettings
from app.db.session import SessionLocal
from app.modules.settings.repository import SettingsRepository
from app.modules.telemetry.consent import TelemetryIdentity, resolve_consent
from app.modules.telemetry.scheduler import TelemetryScheduler
from app.modules.telemetry.schemas import TelemetrySnapshot
from app.modules.telemetry.sender import TelemetrySender

pytestmark = pytest.mark.unit


@pytest.mark.parametrize("environment", [None, False, True])
@pytest.mark.parametrize("saved", ["undecided", "enabled", "disabled"])
def test_saved_consent_cannot_enable_fork_telemetry(environment: bool | None, saved: str) -> None:
    consent = resolve_consent(environment, saved)
    assert consent.state == "disabled" and not consent.active


@pytest.mark.asyncio
async def test_legacy_telemetry_routes_are_inert_after_upgrade(async_client, monkeypatch) -> None:
    monkeypatch.setenv("CODEX_LB_TELEMETRY_ENABLED", "true")
    get_settings.cache_clear()
    try:
        async with SessionLocal() as session:
            row = await SettingsRepository(session).get_or_create()
            row.telemetry_consent = "enabled"
            await session.commit()

        store = Mock(side_effect=AssertionError("Disabled telemetry must not open the consent store"))
        monkeypatch.setattr("app.modules.telemetry.api.TelemetryConsentStore", store)
        path = "/api/settings/telemetry"
        responses = [
            await async_client.get(path + "?include_preview=true"),
            await async_client.put(path, json={"enabled": False}),
            await async_client.put(path, json={"enabled": True}),
        ]
        for response in responses:
            assert response.status_code == 200
            assert response.json() == {"state": "disabled", "active": False, "source": "default", "preview": None}
        store.assert_not_called()
        async with SessionLocal() as session:
            saved = await session.get(DashboardSettings, 1)
            assert saved is not None and saved.telemetry_consent == "enabled"
            assert saved.telemetry_instance_id is None and saved.telemetry_private_key_encrypted is None
    finally:
        get_settings.cache_clear()


@pytest.mark.asyncio
async def test_fork_never_starts_scheduler_or_opens_collector_connection(app_instance, monkeypatch) -> None:
    import app.main as main_module

    factory = Mock(side_effect=AssertionError("Unexpected telemetry scheduler"))
    monkeypatch.setattr(main_module, "build_telemetry_scheduler", factory, raising=False)
    async with app_instance.router.lifespan_context(app_instance):
        factory.assert_not_called()

    session_factory = Mock(side_effect=AssertionError("Unexpected network connection"))
    monkeypatch.setattr("app.modules.telemetry.sender.aiohttp.ClientSession", session_factory)
    context = AsyncMock()
    sender = TelemetrySender(context_provider=context)
    scheduler = TelemetryScheduler(sender=sender)
    await scheduler.start()
    assert scheduler._task is None
    await scheduler._tick()
    await sender.send_snapshot(Mock(spec=TelemetrySnapshot))
    await sender.send_opt_out(Mock(spec=TelemetryIdentity), app_version="1.0.0", deployment_mode="bare", os_arch="test")
    context.assert_not_awaited()
    session_factory.assert_not_called()
