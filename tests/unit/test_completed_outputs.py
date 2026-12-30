from __future__ import annotations

import pytest

from app.core.types import JsonValue
from app.modules.proxy.completed_outputs import CompletedOutputs

pytestmark = pytest.mark.unit


def test_empty_codex_decorations_do_not_duplicate_completed_text() -> None:
    original = {"type": "output_text", "text": "same"}
    reply: JsonValue = {"role": "assistant", "id": "m1", "content": [original]}
    next_item: JsonValue = {"role": "user", "content": "continue"}
    decorated: dict[str, JsonValue] = {**original, "annotations": [], "logprobs": []}
    proof = CompletedOutputs().finish("anchor", [reply])
    assert proof.trim("anchor", [{**reply, "content": [decorated]}, next_item]) == [next_item]
    changes: list[dict[str, JsonValue]] = [
        {"logprobs": [1]},
        {"annotations": [{"type": "file_citation"}]},
        {"text": "changed"},
    ]
    for field in changes:
        changed: dict[str, JsonValue] = {**decorated, **field}
        history: list[JsonValue] = [{**reply, "content": [changed]}, next_item]
        assert proof.trim("anchor", history) == history


def test_output_proof_is_bounded_and_matches_only_the_selected_response() -> None:
    history = CompletedOutputs()
    for idx in range(150):
        history.add({"role": "assistant", "content": str(idx)})
    proof = history.finish("resp", [])
    assert len(proof.items) == 128
    assert all(len(item) == 32 for item in proof.items)
    tail: list[JsonValue] = [{"role": "user", "content": "new"}]
    assistant: JsonValue = {"type": "message", "role": "assistant", "content": "42"}
    assert proof.trim("resp", [assistant, *tail]) == tail
    assert proof.trim("other", [assistant, *tail]) == [assistant, *tail]
    assert proof.trim("resp", [assistant]) == [assistant]
    assert proof.trim("resp", [*tail, assistant]) == [*tail, assistant]
    history.clear()
    assert not history.finish("other", None).items
    assert proof.trim("resp", [assistant, *tail]) == tail


def test_terminal_output_replaces_earlier_attempt_and_preserves_call_identity() -> None:
    history = CompletedOutputs()
    original = {"type": "function_call", "id": "i", "call_id": "c", "name": "echo", "arguments": "{}"}
    prior: JsonValue = {"role": "assistant", "content": "earlier"}
    history.add(prior)
    proof = history.finish("resp", [original])
    result: JsonValue = {"type": "function_call_output", "call_id": "c", "output": "new"}
    assert proof.trim("resp", [original, result]) == [result]
    for difference in (
        {"call_id": "c2"},
        {"id": "different"},
        {"name": "other"},
        {"arguments": "[]"},
        {"status": "in_progress"},
    ):
        inputs: list[JsonValue] = [{**original, **difference}, result]
        assert proof.trim("resp", inputs) == inputs
    assert proof.trim("resp", [prior, result]) == [prior, result]


def test_changed_message_with_same_id_and_unrecognized_outputs_remain() -> None:
    old = {"type": "message", "role": "assistant", "id": "m", "content": "first"}
    changed: JsonValue = {**old, "content": "edited"}
    opaque: JsonValue = {"type": "reasoning", "id": "reason"}
    result: JsonValue = {"role": "user", "content": "continue"}
    proof = CompletedOutputs().finish("anchor", [old, opaque])
    assert proof.trim("anchor", [changed, result]) == [changed, result]
    assert proof.trim("anchor", [old, opaque, result]) == [opaque, result]
    assert proof.trim("anchor", [old, old, result]) == [old, result]


@pytest.mark.parametrize("annotation", [{"type": "file_citation", "file_id": "file_owner"}, {"type": "unknown"}])
def test_annotated_replies_survive_even_when_the_output_matches_exactly(annotation: JsonValue) -> None:
    response: JsonValue = {
        "role": "assistant",
        "type": "message",
        "content": [{"type": "output_text", "text": "attached", "annotations": [annotation]}],
    }
    result: JsonValue = {"role": "user", "content": "next"}
    proof = CompletedOutputs().finish("anchor", [response])
    assert proof.items == ()
    assert proof.trim("anchor", [response, result]) == [response, result]
