"""Scope, lifetime and portable item checks for native HTTP quota recovery."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import replace

import pytest

from app.core.openai.requests import ResponsesRequest
from app.db.models import HttpBridgeSessionState
from app.modules.proxy import codex_bridge_history as history
from app.modules.proxy.continuity import fingerprint_input_items, make_http_bridge_account_neutral_replay_key
from app.modules.proxy.durable_bridge_coordinator import DurableBridgeLookup
from app.modules.proxy.replay_safety import project_codex_bridge_history
from tests.fixtures.native_lite import native_lite_code_mode_turn
from tests.simulation.virtual_time import VirtualClock

_ID = "01999999-1234-7777-9999-123456789012"
_METADATA = "internal_chat_message_metadata_passthrough"


def _example():
    body = native_lite_code_mode_turn()
    for i, prefix in ((0, "at_"), (1, "msg_"), (2, "msg_"), (5, "ctco_"), (7, "fco_")):
        body["input"][i]["id"] = prefix + _ID
    return body


def _store(cache, key):
    body = _example()
    items = body["input"]
    metadata = body["client_metadata"]
    headers = {"thread-id": metadata["thread_id"], "session_id": metadata["session_id"]}
    request = ResponsesRequest.model_validate(body)
    scope = history.native_bridge_scope(request, headers, key)
    assert scope
    original = items[:-2]
    projected = [{k: v for k, v in item.items() if k != "id"} for item in original]
    prefix = history.CodexBridgePrefix(scope, len(original), fingerprint_input_items(original))
    kind, replay = make_http_bridge_account_neutral_replay_key("isolated")
    lookup = DurableBridgeLookup(
        session_id="durable-session",
        canonical_kind=kind,
        canonical_key=replay,
        api_key_scope=key,
        account_id="account-b",
        owner_instance_id="instance",
        owner_epoch=1,
        lease_expires_at=None,
        state=HttpBridgeSessionState.ACTIVE,
        latest_turn_state=None,
        latest_response_id="resp_done",
        latest_input_item_count=len(projected),
        latest_input_full_fingerprint=fingerprint_input_items(projected),
        model=request.model,
        latest_pending_tool_calls={},
    )
    cache.remember(
        session_id=lookup.session_id,
        account_id="account-b",
        scope=scope,
        response_id="resp_done",
        input_fingerprint=lookup.latest_input_full_fingerprint,
        output=[items[-2]],
        prefix=prefix,
        session_kind=kind,
        session_key=replay,
    )
    return request, headers, scope, lookup


def test_scope_and_owner_are_independent_checks():
    cache = history.CodexBridgeHistory(VirtualClock())
    request, headers, scope, lookup = _store(cache, "key-a")
    resumed = cache.resume(scope, request)
    assert resumed is not None
    transfer, updated = resumed
    assert transfer.matches_owner(lookup, None)
    assert transfer.matches_owner(lookup, "resp_done")
    assert not transfer.matches_owner(lookup, "resp_other")
    assert not transfer.matches_owner(replace(lookup, account_id="account-a"), None)
    assert not transfer.matches_owner(replace(lookup, session_id="unrelated"), None)
    assert not transfer.matches_owner(replace(lookup, canonical_kind="thread_header"), None)
    assert cache.project(updated, lookup, scope=scope) is not None
    assert cache.project(updated, replace(lookup, latest_response_id="resp_other"), scope=scope) is None
    other = history.native_bridge_scope(request, headers, "key-b")
    assert other and other != scope
    assert cache.resume(other, request) is None
    assert cache.project(updated, lookup, scope=other) is None
    assert history.native_bridge_scope(request, {**headers, "session-id": "foreign"}, "key-a") is None
    assert history.native_bridge_scope(request, {**headers, "thread-id": "foreign"}, "key-a") is None
    assert history.native_bridge_scope(request, {**headers, "x-codex-turn-state": "provider-owned"}, "key-a") is None


def test_transferred_prefix_requires_exact_history_and_answer():
    cache = history.CodexBridgeHistory(VirtualClock())
    request, _, scope, _ = _store(cache, "secret-key-name")
    for index in (1, -2):
        changed = request.model_copy(deep=True)
        changed.input[index]["content"][0]["text"] = "edited"
        assert cache.resume(scope, changed) is None
    assert cache.resume(scope, request.model_copy(update={"input": request.input[:-1]})) is None
    resumed = cache.resume(scope, request)
    assert resumed is not None
    updated = resumed[1].input
    assert isinstance(updated, list) and isinstance(updated[0], dict)
    assert "id" in request.input[0] and "id" not in updated[0]
    assert updated[-2:] == request.input[-2:]
    stored = repr((cache._entries, cache._transfers))
    for private in ("secret-key-name", "account-b", "durable-session", "resp_done", "call_fixture", "Answer", _ID):
        assert private not in stored


def test_expiration_and_eviction_remove_both_proofs(monkeypatch):
    monkeypatch.setattr(history, "_MAX_TURNS", 2)
    clock = VirtualClock()
    cache = history.CodexBridgeHistory(clock)
    original, _, first, lookup = _store(cache, "one")
    _, _, second, _ = _store(cache, "two")
    _store(cache, "three")
    assert len(cache._entries) == len(cache._transfers) == 2
    assert cache.resume(first, original) is None
    clock.advance(3599)
    resumed = cache.resume(second, original)
    assert resumed is not None
    assert cache.project(resumed[1], lookup, scope=first) is None
    assert cache.project(resumed[1], lookup, scope=second) is not None
    clock.advance(1)
    assert cache.project(resumed[1], lookup, scope=second) is None
    assert cache.resume(second, original) is None


def test_supported_metadata_and_developer_updates_are_preserved_without_mutating_input():
    body = _example()
    items = body["input"]
    items[-2]["content"][0].update(annotations=[], logprobs=None)
    items[-1][_METADATA] = {
        "turn_id": _ID,
        "create_time": 1700000000.5,
        "content_item_kinds": ["input_text"],
        "content_item_metadata": [{"provenance": {"type": "harness", "hook": False, "namespace": "client"}}],
    }
    items.insert(-1, deepcopy(items[2]))
    items.insert(-1, {"type": "configuration_update", "reasoning": {"effort": "medium"}})
    original = deepcopy(body)
    projected = project_codex_bridge_history(body, new_input_at=len(items) - 3, pending_tool_calls={})
    assert projected == [{k: v for k, v in item.items() if k != "id"} for item in items]
    assert body == original


@pytest.mark.parametrize(
    ("index", "fields"),
    [
        (0, {"id": "at_provider"}),
        (5, {"id": "ctco_provider"}),
        (7, {"id": "fco_provider"}),
        (2, {"content": [{"type": "input_file", "file_id": "file_owner"}]}),
        (2, {"role": []}),
        (3, {"type": []}),
        (4, {"namespace": "host"}),
        (6, {"call_id": {}}),
        (7, {"output": [{"type": "input_image", "file_id": "file_owner"}]}),
        (-1, {"content": [{"type": "input_image", "file_id": "file_owner"}]}),
        (-1, {_METADATA: {"turn_id": 42}}),
        (-1, {_METADATA: {"turn_id": _ID, "create_time": True}}),
        (-1, {_METADATA: {"turn_id": _ID, "content_item_kinds": [1]}}),
        (-1, {_METADATA: {"turn_id": _ID, "content_item_metadata": [{"provenance": {"type": "host", "handle": 1}}]}}),
        (-1, {_METADATA: {"turn_id": _ID, "content_item_metadata": [{"provenance": {"type": [], "hook": 1}}]}}),
        (-2, {"content": [{"type": "output_text", "text": "Answer", "annotations": [{"file_id": "file_owner"}]}]}),
    ],
)
def test_foreign_handles_and_malformed_metadata_refuse_projection(index, fields):
    body = _example()
    items = body["input"]
    items[index].update(fields)
    assert project_codex_bridge_history(body, new_input_at=len(items) - 1, pending_tool_calls={}) is None
