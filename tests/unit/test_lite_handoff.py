"""Bounded transfer evidence only changes a matching outbound Lite transcript."""

from __future__ import annotations

from copy import deepcopy

import pytest

from app.core.openai.requests import ResponsesRequest
from app.modules.proxy import lite_handoff
from app.modules.proxy._service.streaming.retry import _project_unanchored_account_neutral_replay
from app.modules.proxy.lite_handoff import LiteHandoffCache
from tests.fixtures.native_lite import native_lite_turn
from tests.simulation.virtual_time import VirtualClock

pytestmark = pytest.mark.unit

_TOKEN = "http_turn_" + "2" * 32


def _transfer(cache, *, key="key-one", incoming_token=None):
    data = native_lite_turn()
    metadata = data["client_metadata"]
    headers = {"originator": "codex_exec", "Thread-Id": metadata["thread_id"], "Session_Id": metadata["session_id"]}
    if incoming_token:
        headers["x-codex-turn-state"] = incoming_token
    data["input"].insert(4, {"type": "reasoning", "id": "rs_old", "summary": [], "encrypted_content": "expired"})
    payload = ResponsesRequest.model_validate(data)
    result = _project_unanchored_account_neutral_replay(
        payload, native_headers=headers, api_key_id=key, issued_turn_state=_TOKEN
    )
    assert result is not None
    projected, prefix = result
    assert prefix is not None
    cache.remember(prefix, "account-new")
    return data, headers, projected


@pytest.mark.parametrize("key", [None, "key-one"])
def test_lite_prefix_is_exact_and_never_mutates_the_client_or_new_owner_items(key):
    cache = LiteHandoffCache(VirtualClock())
    data, headers, projected = _transfer(cache, key=key)
    echoed = {**headers, "x-codex-turn-state": _TOKEN}
    retry = ResponsesRequest.model_validate(data)
    proof = cache.match_http(retry, echoed, api_key_id=key)
    assert proof is not None
    assert proof.for_account("account-new", retry).to_payload() == projected.to_payload()
    assert proof.for_account("account-old", retry) is retry
    data["client_metadata"]["turn_id"] = "12345678-1234-4000-8000-012345678904"
    suffix = [
        {"type": "reasoning", "id": "rs_new", "summary": [], "encrypted_content": "new"},
        {"type": "function_call", "id": "fc_new", "call_id": "call_new", "name": "echo", "arguments": "{}"},
        {"type": "function_call_output", "id": "fo_new", "call_id": "call_new", "output": "fresh"},
        {**data["input"][-2], "id": "msg_fresh_answer"},
        {**data["input"][-1], "id": "msg_more_images"},
    ]
    data["input"].extend(suffix)
    payload = ResponsesRequest.model_validate(data)
    before = deepcopy(payload.model_dump_for_forwarding())
    proof = cache.match_http(payload, headers, api_key_id=key)
    assert proof is not None
    result = proof.for_account("account-new", payload).model_dump_for_forwarding()
    assert result == {**before, "input": [*projected.input, *suffix]}
    assert payload.model_dump_for_forwarding() == before
    assert cache.match_http(payload, echoed, api_key_id=key) is None
    assert cache.match_http(payload, headers, api_key_id="key-two") is None
    assert cache.match_http(payload, headers, api_key_id="key-one" if key is None else None) is None


@pytest.mark.parametrize(
    "case",
    [
        "provider_token",
        "different_token",
        "unissued_token",
        "other_turn",
        "extended_echo",
        "model",
        "thread",
        "session",
        "missing_header",
        "mismatched_header",
        "stainless",
        "previous_response",
        "conversation",
        "shorter",
        "different_item_id",
        "different_reasoning",
        "different_image",
        "unknown_control",
        "opaque_suffix",
        "file_suffix",
        "orphan_suffix",
        "malformed_metadata",
        "changed_setup",
    ],
)
def test_other_requests_cannot_reuse_lite_handoff_evidence(case):
    cache = LiteHandoffCache(VirtualClock())
    data, headers, _ = _transfer(cache, incoming_token=_TOKEN if case == "unissued_token" else None)
    metadata = data["client_metadata"]
    items = data["input"]
    if case == "provider_token":
        headers["x-codex-turn-state"] = "provider-owned"
    elif case == "different_token":
        headers["x-codex-turn-state"] = "http_turn_" + "3" * 32
    elif case == "other_turn":
        headers["x-codex-turn-state"] = _TOKEN
        metadata["turn_id"] = metadata["session_id"]
    elif case == "extended_echo":
        headers["x-codex-turn-state"] = _TOKEN
        items.append({**items[-1], "id": "msg_added"})
    elif case == "model":
        data["model"] = "gpt-5.5"
    elif case == "thread":
        headers["Thread-Id"] = metadata["thread_id"] = metadata["turn_id"]
    elif case == "session":
        headers["Session_Id"] = metadata["session_id"] = metadata["turn_id"]
    elif case == "missing_header":
        headers.pop("Session_Id")
    elif case == "mismatched_header":
        headers["Thread-Id"] = metadata["session_id"]
    elif case == "stainless":
        headers["X-Stainless-Retry-Count"] = "1"
    elif case == "previous_response":
        data["previous_response_id"] = "resp_owner"
    elif case == "conversation":
        data["conversation"] = "conv_owner"
    elif case == "shorter":
        items.pop()
    elif case == "different_item_id":
        items[3]["id"] = "other"
    elif case == "different_reasoning":
        items[4]["encrypted_content"] = "other"
    elif case == "different_image":
        items[-1]["content"][1]["image_url"] = "data:image/png;base64,Yg=="
    elif case == "unknown_control":
        metadata["opaque"] = "new"
    elif case == "opaque_suffix":
        items.append({"type": "compaction", "encrypted_content": "owner-bound"})
    elif case == "file_suffix":
        items.append({**items[-1], "content": [{"type": "input_file", "file_id": "file_pinned"}]})
    elif case == "orphan_suffix":
        items.append({"type": "function_call_output", "call_id": "call_missing", "output": "unknown"})
    elif case == "malformed_metadata":
        data["client_metadata"] = "invalid"
    elif case == "changed_setup":
        items[1]["content"][0]["text"] = "Other instructions"
    payload = ResponsesRequest.model_validate(data)
    assert cache.match_http(payload, headers, api_key_id="key-one") is None


def test_later_retry_requires_the_new_token_and_entire_suffix_without_renewing_expiry():
    clock = VirtualClock()
    cache = LiteHandoffCache(clock)
    data, headers, _ = _transfer(cache)
    clock.advance(lite_handoff._MAX_AGE_SECONDS - 1)
    token = "http_turn_" + "4" * 32
    data["client_metadata"]["turn_id"] = "12345678-1234-4000-8000-012345678908"
    data["input"].extend(deepcopy(data["input"][-2:]))
    data["input"][-2]["id"] = "msg_new_answer"
    data["input"][-1]["id"] = "msg_new_question"
    payload = ResponsesRequest.model_validate(data)
    matching = cache.match_http(payload, headers, api_key_id="key-one", issued_turn_state=token)
    assert matching is not None
    echoed = {**headers, "x-codex-turn-state": token}
    assert matching.for_account("other", payload) is payload
    assert cache.match_http(payload, echoed, api_key_id="key-one") is None
    expected = matching.for_account("account-new", payload)
    repeated = cache.match_http(payload, echoed, api_key_id="key-one")
    assert repeated is not None and repeated.for_account("account-new", payload) == expected
    data["input"][-1]["content"][1]["image_url"] = "data:image/png;base64,Yg=="
    assert cache.match_http(ResponsesRequest.model_validate(data), echoed, api_key_id="key-one") is None
    clock.advance(1)
    assert cache.match_http(payload, echoed, api_key_id="key-one") is None


def test_lite_transfer_evidence_expires_and_is_bounded_and_process_local(monkeypatch):
    monkeypatch.setattr(lite_handoff, "_MAX_SCOPES", 2)
    clock = VirtualClock()
    cache = LiteHandoffCache(clock)
    data, headers, _ = _transfer(cache, key="key-one")
    payload = ResponsesRequest.model_validate(data)
    assert LiteHandoffCache(clock).match_http(payload, headers, api_key_id="key-one") is None
    _transfer(cache, key="key-two")
    _transfer(cache, key="key-three")
    assert len(cache._entries) == 2
    assert cache.match_http(payload, headers, api_key_id="key-one") is None
    stored = repr(cache._entries)
    for value in ("key-two", "account-new", _TOKEN, headers["Thread-Id"], "expired", "image/png", "Base", "echo"):
        assert value not in stored
    clock.advance(lite_handoff._MAX_AGE_SECONDS - 1)
    assert cache.match_http(payload, headers, api_key_id="key-two") is not None
    clock.advance(1)
    assert cache.match_http(payload, headers, api_key_id="key-two") is None
