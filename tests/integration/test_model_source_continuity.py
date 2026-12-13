from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi.responses import JSONResponse

from app.dependencies import get_proxy_service_for_app
from app.modules.proxy import api
from tests.integration.model_source_helpers import _create_model_source, _enable_api_key_auth, _free_port

pytestmark = pytest.mark.integration


@pytest.mark.asyncio
@pytest.mark.parametrize("path", ["/backend-api/codex/responses", "/v1/responses"])
@pytest.mark.parametrize("enabled", [True, False])
@pytest.mark.parametrize("stream", [True, False])
async def test_candidate_source_checks_key_scoped_owner_before_dispatch_or_denial(
    async_client, app_instance, monkeypatch, path, enabled, stream
):
    await _enable_api_key_auth(async_client)
    model = "shared-response-model"
    source_id = await _create_model_source(
        async_client,
        name="overlap",
        model=model,
        base_url=f"http://127.0.0.1:{_free_port()}/v1",
        supports_responses=True,
    )
    if not enabled:
        changed = await async_client.patch(f"/api/model-sources/{source_id}", json={"isEnabled": False})
        assert changed.status_code == 200
    first, other = [
        (await async_client.post("/api/api-keys/", json={"name": name})).json() for name in ("first", "other")
    ]
    service = get_proxy_service_for_app(app_instance)
    marker = "registered-marker"
    bound = "http_turn_" + "a" * 32
    placeholder = "turn_" + "b" * 32

    async def lookup(*, turn_state, api_key_id):
        if turn_state in {marker, bound} and api_key_id == first["id"]:
            return SimpleNamespace(account_id="owner-one", session_id="session-one")
        return None

    scoped_lookup = AsyncMock(side_effect=lookup)
    monkeypatch.setattr(service._durable_bridge, "lookup_turn_state_target", scoped_lookup)
    previous = AsyncMock(return_value="owner-one")
    monkeypatch.setattr(service, "_resolve_websocket_previous_response_owner", previous)
    subscription = AsyncMock(return_value=JSONResponse({"path": "subscription"}))
    external = AsyncMock(return_value=JSONResponse({"path": "external"}))
    monkeypatch.setattr(api, "_stream_responses" if stream else "_collect_responses", subscription)
    monkeypatch.setattr(api, "_source_responses_response", external)

    async def send(key, turn=None, previous_id=None, slug=model):
        headers = {"authorization": "Bearer " + key["key"]}
        if turn:
            headers["x-codex-turn-state"] = turn
        body = {"model": slug, "instructions": "", "input": "Continue", "stream": stream}
        if previous_id:
            body["previous_response_id"] = previous_id
        return await async_client.post(path, headers=headers, json=body)

    for turn, previous_id in ((marker, None), (bound, None), (marker, "r1"), (None, "r1")):
        response = await send(first, turn, previous_id)
        assert response.status_code == 200, response.text
        assert response.json() == {"path": "subscription"}
    assert previous.await_count == 2
    assert previous.await_args is not None
    assert previous.await_args.kwargs["api_key"].id == first["id"]
    assert scoped_lookup.await_count == 3

    wrong_key = await send(other, marker)
    assert wrong_key.status_code == 502
    assert wrong_key.json()["error"]["code"] == "turn_state_owner_unavailable"
    previous.return_value = "different-owner"
    conflict = await send(first, marker, "r2")
    assert conflict.status_code == 502
    assert conflict.json()["error"]["code"] == "continuity_owner_conflict"
    assert "owner-one" not in conflict.text and "different-owner" not in conflict.text
    assert subscription.await_count == 4
    external.assert_not_awaited()

    # No candidate means no additional continuity query in the source selector.
    scoped_lookup.reset_mock()
    assert (await send(first, marker, slug="unclaimed-model")).json() == {"path": "subscription"}
    scoped_lookup.assert_not_awaited()

    previous.return_value = None
    for turn, previous_id in ((placeholder, None), (bound, None), (None, "resp_opaque"), (None, None)):
        response = await send(other, turn, previous_id)
        if enabled:
            assert response.status_code == 200
            assert response.json() == {"path": "external"}
        else:
            assert response.status_code == 503
            assert response.json()["error"]["code"] == "model_source_disabled"
    assert external.await_count == (4 if enabled else 0)
    assert subscription.await_count == 5
