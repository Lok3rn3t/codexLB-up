from __future__ import annotations

from copy import deepcopy

import pytest

from app.core.openai.requests import ResponsesRequest
from app.modules.proxy._service.streaming.retry import _project_unanchored_account_neutral_replay
from app.modules.proxy.replay_safety import responses_payload_is_account_neutral_fresh_replay
from tests.fixtures.native_lite import native_lite_code_mode_turn, native_lite_turn

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    "case",
    [
        "completed",
        "missing",
        "duplicate",
        "shadow",
        "mismatched_kind",
        "different_group",
        "unrecognized",
        "blank_id",
        "missing_result",
        "hidden_reference",
        "output_namespace",
        "encrypted_arguments",
        "blank_namespace",
        "object_name",
        "empty_result_id",
    ],
)
def test_only_unambiguous_completed_code_mode_history_can_move(case):
    data = native_lite_code_mode_turn()
    items = data["input"]
    tools = items[0]["tools"]
    declarations = tools[0]["tools"]
    if case == "missing":
        declarations.pop()
    elif case == "duplicate":
        declarations.append(deepcopy(declarations[-2]))
    elif case == "shadow":
        tools.append(deepcopy(declarations[-1]))
    elif case == "mismatched_kind":
        declarations[-2]["type"] = "function"
    elif case == "different_group":
        tools[0]["name"] = items[4]["namespace"] = "another"
    elif case == "unrecognized":
        declarations[-1]["name"] = items[6]["name"] = "spawn_agent"
    elif case == "blank_id":
        items[4]["call_id"] = items[5]["call_id"] = " "
    elif case == "missing_result":
        items.pop(7)
    elif case == "hidden_reference":
        items[7]["output"] = [{"type": "input_image", "file_id": "file_owner"}]
    elif case == "output_namespace":
        items[7]["namespace"] = "functions"
    elif case == "encrypted_arguments":
        items[6]["encrypted_function_args"] = ["opaque"]
    elif case == "blank_namespace":
        items[4]["namespace"] = ""
    elif case == "object_name":
        items[4]["name"] = {}
    elif case == "empty_result_id":
        items[7]["call_id"] = ""

    payload = ResponsesRequest.model_validate(data)
    original = deepcopy(payload.model_dump_for_forwarding())
    assert _project_unanchored_account_neutral_replay(payload) is None
    result = _project_unanchored_account_neutral_replay(payload, native_headers={})
    assert payload.model_dump_for_forwarding() == original
    if case != "completed":
        assert result is None
        return
    assert result is not None
    projected, _ = result
    assert not responses_payload_is_account_neutral_fresh_replay(projected.to_replay_safety_payload())
    assert isinstance(projected.input, list)
    assert projected.input[4:8] == items[4:8]
    wire = projected.to_payload()["input"]
    assert isinstance(wire, list) and isinstance(wire[0], dict)
    assert all(isinstance(item, dict) and "namespace" not in item for item in wire)
    assert wire[0]["tools"] == tools
    assert wire[4:8] == [{k: v for k, v in item.items() if k != "namespace"} for item in items[4:8]]


def test_native_lite_quota_projection_is_scoped_and_lossless():
    payload = ResponsesRequest.model_validate(native_lite_turn())
    original = deepcopy(payload.to_payload())
    assert _project_unanchored_account_neutral_replay(payload) is None
    result = _project_unanchored_account_neutral_replay(payload, native_headers={})
    assert result is not None
    projected, prefix = result
    assert prefix is None
    assert payload.to_payload() == original
    expected = deepcopy(original)
    items = expected["input"]
    assert isinstance(items, list)
    for item in items:
        assert isinstance(item, dict)
        del item["id"]
    assert projected.to_payload() == expected
    assert not responses_payload_is_account_neutral_fresh_replay(projected.to_replay_safety_payload())


@pytest.mark.parametrize(
    ("path", "value"),
    [
        (("previous_response_id",), "resp_old"),
        (("conversation",), "conv_live"),
        (("reasoning", "context"), "unknown"),
        (("reasoning", "context"), {"file_id": "file_id"}),
        (("reasoning", "experimental"), {"persistent": {"deadline": "1h"}}),
        (("client_metadata", "turn_id"), "file_1"),
        (("client_metadata", "session_id"), "not-a-uuid"),
        (("client_metadata", "turn_id"), None),
        (("client_metadata", "thread_id"), []),
        (("client_metadata", "originator"), {}),
        (("tools",), [{"type": "mcp", "server_label": "private"}]),
        (("client_metadata", "originator"), "unrecognized"),
        (("client_metadata", "opaque"), "private"),
        (("input", 0, "tools", 0, "server_label"), "hosted"),
        (("input", 0, "tools", 0, "tools", 0, "type"), "mcp"),
        (("input", 0, "tools", 0, "tools", 0, "defer_loading"), "true"),
        (("input", 0, "tools", 0, "tools", 0), {"type": "namespace", "name": "inner", "tools": []}),
        (("input", 0, "tools", 0, "tools", 0, "file_id"), "file_1"),
        (("input", 0, "tools", 0, "tools", 0, "type"), []),
        (("input", 0, "encrypted_content"), "opaque"),
        (("input", 1, "content", 0), {"type": "input_file", "file_id": "file_1"}),
        (("input", 2, "content", 0), {"type": "input_image", "image_url": "data:image/png;base64,WA=="}),
        (("input", 2, "content", 0, "text"), " "),
        (("input", 2, "status"), "in_progress"),
        (("input", 3), {"type": "compaction", "encrypted_content": "opaque"}),
        (("input", 4), {"type": "function_call_output", "call_id": "call_x", "output": "orphan"}),
        (("input", 4, "phase"), "commentary"),
        (("input", 4, "status"), "in_progress"),
        (("input", 5, "content", 1), {"type": "input_image", "file_id": "file_1"}),
        (("input", 5, "content", 1), {"type": "input_image", "image_url": "file:///private"}),
        (("input", 5, "role"), "developer"),
    ],
)
def test_native_lite_quota_projection_rejects_unsupported_state(path, value):
    data = native_lite_turn()
    target = data
    for part in path[:-1]:
        target = target[part]
    target[path[-1]] = value
    payload = ResponsesRequest.model_validate(data)
    assert _project_unanchored_account_neutral_replay(payload, native_headers={}) is None


@pytest.mark.parametrize("mode", ["complete", "orphan", "missing_output", "duplicate", "opaque", "pending", "partial"])
def test_native_lite_history_needs_a_finished_tool_pair_and_an_answer(mode):
    data = native_lite_turn()
    call = {"type": "function_call", "id": "fc_old", "call_id": "call_one", "name": "echo", "arguments": "{}"}
    output = {"type": "function_call_output", "id": "fo_old", "call_id": "call_one", "output": "Echo"}
    reasoning = {"type": "reasoning", "id": "rs_old", "summary": [], "encrypted_content": "opaque"}
    history = [reasoning, call, output]
    if mode == "orphan":
        history.remove(call)
    elif mode == "missing_output":
        history.remove(output)
    elif mode == "duplicate":
        history.extend([call, output])
    elif mode == "opaque":
        call["encrypted_function_args"] = "private"
    elif mode == "pending":
        call["status"] = "in_progress"
    elif mode == "partial":
        data["input"].pop(4)
    data["input"][4:4] = history
    payload = ResponsesRequest.model_validate(data)
    result = _project_unanchored_account_neutral_replay(payload, native_headers={})
    if mode != "complete":
        assert result is None
        return
    assert result is not None
    projected, _ = result
    items = projected.to_payload()["input"]
    assert isinstance(items, list)
    assert items[4:6] == [{k: v for k, v in item.items() if k != "id"} for item in (call, output)]
    assert "opaque" not in str(items)


@pytest.mark.parametrize(
    "case",
    ["completed", "legacy_answer", "interrupted", "later_exchange", "pending_call", "in_progress", "user_phase"],
)
def test_progress_requires_a_completed_answer_in_its_own_exchange(case):
    data = native_lite_turn()
    items = data["input"]
    answer = items[-2]
    progress = {**answer, "id": "msg_progress", "phase": "commentary"}
    if case != "legacy_answer":
        answer["phase"] = "final_answer"
    call = {"type": "function_call", "call_id": "call_test", "name": "echo", "arguments": "{}"}
    output = {"type": "function_call_output", "call_id": "call_test", "output": "Value"}
    items[4:4] = [progress, call, output]
    if case == "interrupted":
        items.remove(answer)
    elif case == "later_exchange":
        items.insert(-2, {**items[-1], "id": "msg_interrupt"})
    elif case == "pending_call":
        items.remove(output)
    elif case == "in_progress":
        progress["status"] = "in_progress"
    elif case == "user_phase":
        items[-1]["phase"] = "commentary"
    payload = ResponsesRequest.model_validate(data)
    result = _project_unanchored_account_neutral_replay(payload, native_headers={})
    if case in ("completed", "legacy_answer"):
        assert result is not None
        assert result[0].input == [{key: value for key, value in item.items() if key != "id"} for item in items]
    else:
        assert result is None
