from __future__ import annotations

from datetime import timedelta

import pytest

from app.core.utils.time import utcnow
from app.db.session import SessionLocal
from app.modules.request_logs.repository import RequestLogsRepository

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
async def test_tier_status_precedes_pagination_facets_counts_and_conversation_costs(async_client, db_setup):
    now = utcnow()
    cases = [
        ("missing", "priority", None, "astra"),
        ("blank", "ultrafast", "  ", "sol"),
        ("changed", "priority", "default", "astra"),
        ("same", "ultrafast", "ultrafast", "sol"),
        ("fast", " FAST ", "Priority", "sol"),
        ("reverse", "priority", "fast", "sol"),
        ("unspecified", None, "default", "legacy"),
        ("historical", None, None, "legacy"),
        ("no_request", "  ", "priority", "legacy"),
        ("hidden", "priority", None, "deleted"),
    ]
    async with SessionLocal() as session:
        for index, (name, requested, actual, model) in enumerate(cases):
            row = await RequestLogsRepository(session).add_log(
                account_id=None,
                request_id=name,
                model=model,
                input_tokens=1,
                output_tokens=1,
                status="success",
                error_code=None,
                requested_at=now - timedelta(seconds=index),
                latency_ms=234,
                latency_first_upstream_event_ms=0,
                latency_response_created_ms=41 if actual else None,
                service_tier=actual or requested or "priority",
                requested_service_tier=requested,
                actual_service_tier=actual,
                cost_usd=0.25,
                conversation_id="conv-tier",
            )
            if name == "hidden":
                row.deleted_at = now
                await session.commit()

    async def logs(**params):
        response = await async_client.get("/api/request-logs", params=params)
        assert response.status_code == 200
        return response.json()

    assert (await logs())["total"] == 9
    first = await logs(tierStatus="unconfirmed", limit=1)
    assert first["total"] == 2
    assert first["hasMore"] is True
    [row] = first["requests"]
    assert row["requestId"] == "missing"
    assert row["actualServiceTier"] is None
    assert row["serviceTier"] == row["requestedServiceTier"] == "priority"
    assert row["latencyFirstUpstreamEventMs"] == 0
    assert row["latencyResponseCreatedMs"] is None

    second = await logs(tierStatus="unconfirmed", limit=1, offset=1)
    assert second["requests"][0]["requestId"] == "blank"
    assert second["total"] == 2 and second["hasMore"] is False
    different = await logs(tierStatus="different")
    assert different["total"] == 1
    assert different["requests"][0]["requestId"] == "changed"
    assert different["requests"][0]["latencyResponseCreatedMs"] == 41
    matched = await logs(tierStatus="matched")
    assert matched["total"] == 3
    assert {item["requestId"] for item in matched["requests"]} == {"same", "fast", "reverse"}
    assert (await logs(tierStatus="different", model="sol"))["total"] == 0
    assert (await logs(tierStatus="unconfirmed", timeframe="24h"))["total"] == 2
    assert (await logs(tierStatus="different", timeframe="24h"))["total"] == 1
    assert (await logs())["total"] == 9
    aggregate = await logs(tierStatus="unconfirmed", conversation_id="conv-tier", limit=1)
    assert aggregate["conversation"] == {"requestCount": 2, "aggregatedCostUsd": 0.5}

    for tier, expected in (("matched", {"sol"}), ("different", {"astra"}), ("unconfirmed", {"astra", "sol"})):
        options = await async_client.get("/api/request-logs/options", params={"tierStatus": tier})
        assert options.status_code == 200
        assert {item["model"] for item in options.json()["modelOptions"]} == expected


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/api/request-logs", "/api/request-logs/options"])
async def test_invalid_tier_status_is_rejected(async_client, path):
    response = await async_client.get(path, params={"tierStatus": "priority"})
    assert response.status_code == 422
