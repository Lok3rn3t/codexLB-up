from __future__ import annotations

from types import SimpleNamespace
from typing import cast

import pytest

from app.core.exceptions import ProxyReasoningConflict, ProxyReasoningEffortNotAllowed
from app.core.openai.model_registry import ModelRegistry, parse_upstream_model
from app.core.openai.reasoning import ReasoningTurn, ultra_wire_effort
from app.core.openai.requests import ResponsesCompactRequest, ResponsesRequest
from app.core.types import JsonValue
from app.modules.api_keys.service import ApiKeyData
from app.modules.proxy.request_policy import apply_api_key_enforcement

_ASTRA = "gpt-6.3-astra"
_BASE = {"model": _ASTRA, "instructions": "test", "input": []}
_DEADLINE = {"experimental": {"persistent": {"deadline": "24h"}}}


def _key(*, allowed: list[str] | None = None, fixed: str | None = None) -> ApiKeyData:
    return cast(
        ApiKeyData,
        SimpleNamespace(
            id="mode-test",
            enforced_model=None,
            enforced_service_tier=None,
            enforced_reasoning_effort=fixed,
            allowed_reasoning_efforts=allowed,
        ),
    )


def _update(effort: str) -> dict[str, JsonValue]:
    return {"type": "configuration_update", "reasoning": {"effort": effort, "summary": "auto"}}


def _marker(text: str, role: str = "developer") -> dict[str, JsonValue]:
    return {
        "type": "message",
        "role": role,
        "content": [
            {
                "type": "input_text",
                "text": f"<multi_agent_mode>{text}</multi_agent_mode>",
            }
        ],
    }


@pytest.mark.parametrize(
    ("levels", "preferred", "expected"),
    [
        (["low", "xhigh", "max", "ultra", "persistent"], "xhigh", "xhigh"),
        (["low", "max", "high", "ultra"], "xhigh", "max"),
        (["low", "high", "persistent", "ultra"], "ultra", "high"),
        (["low", "xhigh", "ultra"], None, "xhigh"),
        (["ultra", "persistent"], None, "medium"),
        ([], None, "medium"),
    ],
)
def test_ultra_follows_advertised_fixed_levels(levels, preferred, expected) -> None:
    model = parse_upstream_model(
        {
            "slug": "test",
            "supported_reasoning_levels": [{"effort": level, "description": level} for level in levels],
            "multi_agent_reasoning_effort": preferred,
        }
    )
    assert ultra_wire_effort(model) == expected
    assert ultra_wire_effort(None) == "max"


@pytest.mark.parametrize("request_type", [ResponsesRequest, ResponsesCompactRequest])
@pytest.mark.parametrize(
    ("raw", "mode", "wire"),
    [
        (" ULTRA ", "ultra", "xhigh"),
        ("persistent", "persistent", "disabled"),
        ("disabled", "persistent", "disabled"),
    ],
)
def test_modes_lower_once_without_leaking_policy_state(request_type, raw, mode, wire) -> None:
    registry = ModelRegistry()
    request = request_type.model_validate(
        {
            **_BASE,
            "reasoning": {"effort": raw, "summary": "auto"},
            "service_tier": "fast",
        }
    )
    key = _key(allowed=[mode])
    for _ in range(2):
        apply_api_key_enforcement(request, key, registry=registry)
        body = request.to_payload()
        assert body["reasoning"] == {"effort": wire, "summary": "auto"}
        assert body["service_tier"] == "priority"
        assert request.reasoning_turn.mode == mode
        assert request.reasoning_turn.effort == wire
        assert not any("codex_lb" in field or field == "reasoning_turn" for field in body)


@pytest.mark.parametrize(
    "control",
    [
        {"thinking": "persistent"},
        {"reasoning_effort": "persistent"},
        {"reasoningEffort": "disabled"},
        {"reasoning": {"effort": "disabled"}},
        {"input": [_update("persistent")]},
        {"reasoning": _DEADLINE},
    ],
)
def test_disallowed_persistent_is_rejected_before_dispatch(control) -> None:
    request = ResponsesRequest.model_validate({**_BASE, **control})
    with pytest.raises(ProxyReasoningEffortNotAllowed):
        apply_api_key_enforcement(request, _key(allowed=["high"]))


@pytest.mark.parametrize("key", [None, _key(allowed=["persistent"]), _key(fixed="persistent")])
def test_public_deadline_preserves_clock_without_inventing_an_effort(key) -> None:
    request = ResponsesRequest.model_validate({**_BASE, "reasoning": _DEADLINE, "tools": [{"type": "clock"}]})
    apply_api_key_enforcement(request, key)
    assert request.reasoning_turn == ReasoningTurn(None, "persistent")
    assert request.to_payload()["reasoning"] == _DEADLINE
    assert request.to_payload()["tools"] == [{"type": "clock"}]


def test_deadline_conflicts_are_explicit() -> None:
    deadline = {**_BASE, "reasoning": _DEADLINE}
    with pytest.raises(ProxyReasoningEffortNotAllowed):
        apply_api_key_enforcement(ResponsesRequest.model_validate(deadline), _key(fixed="high"))
    for control in (
        {"reasoning": {**_DEADLINE, "effort": "high"}},
        {"input": [_update("high")]},
        {"thinking": "ultra"},
    ):
        with pytest.raises(ProxyReasoningConflict):
            apply_api_key_enforcement(ResponsesRequest.model_validate({**deadline, **control}), None)


@pytest.mark.parametrize(("baseline", "expected"), [("max", "disabled"), ("disabled", "disabled"), (None, None)])
def test_allowed_update_replaces_unauthorized_history_and_baseline(baseline, expected) -> None:
    history = [_update("max"), _update("persistent")]
    request = ResponsesRequest.model_validate({**_BASE, "reasoning": {"effort": baseline}, "input": history})
    apply_api_key_enforcement(request, _key(allowed=["persistent"]))
    assert request.reasoning is not None and request.reasoning.effort == expected
    assert request.input == [_update("disabled"), _update("disabled")]
    assert history == [_update("max"), _update("persistent")]
    assert request.reasoning_turn.mode == "persistent"


def test_latest_update_is_authorized_and_fixed_key_governs_every_update() -> None:
    request = ResponsesRequest.model_validate(
        {
            **_BASE,
            "reasoning": {"effort": "high"},
            "input": [_update("disabled"), _update("ultra")],
        }
    )
    with pytest.raises(ProxyReasoningEffortNotAllowed):
        apply_api_key_enforcement(request, _key(allowed=["persistent", "high"]))
    apply_api_key_enforcement(request, _key(fixed="high"))
    assert request.input == [_update("high"), _update("high")]
    assert request.reasoning_turn.effort == "high"
    assert request.reasoning_turn.mode is None


def test_native_marker_only_affects_display_and_latest_marker_wins() -> None:
    registry = ModelRegistry()
    text = "Proactive multi-agent delegation is active."
    marker = _marker(text)
    for effort, items, mode in (
        ("xhigh", [], None),
        ("max", [], None),
        ("xhigh", [_marker(text, "user")], None),
        ("xhigh", [marker], "ultra"),
        ("max", [marker], None),
        ("xhigh", [marker, _marker("Proactive delegation is off.")], None),
    ):
        request = ResponsesRequest.model_validate({**_BASE, "reasoning": {"effort": effort}, "input": items})
        apply_api_key_enforcement(request, _key(allowed=[effort]), registry=registry)
        assert request.reasoning_turn.mode == mode
        with pytest.raises(ProxyReasoningEffortNotAllowed):
            apply_api_key_enforcement(request, _key(allowed=["ultra"]), registry=registry)


def test_rechecking_an_update_and_its_continuation_keeps_the_client_selection() -> None:
    registry = ModelRegistry()
    key = _key(allowed=["high", "ultra"])
    baseline = {**_BASE, "reasoning": {"effort": "high"}}
    changed = ResponsesRequest.model_validate({**baseline, "input": [_update("ultra")]})
    for _ in range(2):
        apply_api_key_enforcement(changed, key, registry=registry)
        assert changed.input == [_update("xhigh")]
    followup = ResponsesRequest.model_validate(baseline)
    apply_api_key_enforcement(followup, key, registry=registry, previous_turn=changed.reasoning_turn)
    assert followup.reasoning_turn == changed.reasoning_turn
    with pytest.raises(ProxyReasoningEffortNotAllowed):
        apply_api_key_enforcement(followup, _key(allowed=["high"]), previous_turn=changed.reasoning_turn)
    reset = ResponsesRequest.model_validate({**_BASE, "reasoning": {"effort": "low"}})
    apply_api_key_enforcement(reset, None, previous_turn=changed.reasoning_turn)
    assert reset.reasoning_turn.effort == "low" and reset.reasoning_turn.mode is None
