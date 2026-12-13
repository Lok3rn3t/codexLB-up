"""Reasoning values shared by Codex requests, catalogs and operator controls."""

from __future__ import annotations

from collections.abc import Iterator
from dataclasses import dataclass

from app.core.openai.model_registry import ModelRegistry, UpstreamModel, get_model_registry
from app.core.types import JsonValue
from app.core.utils.json_guards import is_json_list, is_json_mapping

SELECTABLE_REASONING_EFFORTS = ("minimal", "low", "medium", "high", "xhigh", "max", "ultra", "persistent")
CODEX_MODES = ("ultra", "persistent")


@dataclass(frozen=True, slots=True)
class ReasoningTurn:
    """Effective wire effort and observable mode, never serialized into the upstream request."""

    effort: str | None
    mode: str | None = None
    # Codex pins the first effort while subsequent changes ride in input.
    # A matching continuation can omit an unchanged configuration update.
    baseline: str | None = None
    update: str | None = None

    @property
    def has_deadline(self) -> bool:
        return self.mode == "persistent" and self.effort is None


def policy_effort(effort: str | None) -> str | None:
    """Codex sends the disabled sentinel for Persistent. Keep fixed levels distinct."""
    return "persistent" if effort == "disabled" else effort


def reasoning_model(model: str | None, registry: ModelRegistry | None = None) -> UpstreamModel | None:
    if not model:
        return None
    models = (registry or get_model_registry()).get_models_with_fallback()
    return models.get(model) or models.get(model.strip().lower())


def ultra_wire_effort(model: UpstreamModel | None) -> str:
    """Mirror Codex ModelInfo::resolve_reasoning_effort for advertised fixed levels."""
    if model is None:
        return "max"  # Preserve compatibility for an unknown slug.
    fixed = [level.effort for level in model.supported_reasoning_levels if level.effort not in CODEX_MODES]
    preferred = model.raw.get("multi_agent_reasoning_effort")
    if isinstance(preferred, str) and preferred in fixed:
        return preferred
    if "max" in fixed:
        return "max"
    return fixed[-1] if fixed else "medium"


def resolve_wire_reasoning_effort(
    effort: str,
    *,
    model: str | None = None,
    registry: ModelRegistry | None = None,
    source_model: UpstreamModel | None = None,
) -> str:
    selected = effort.strip().lower()
    if selected == "ultra":
        return ultra_wire_effort(source_model or reasoning_model(model, registry))
    if selected in ("persistent", "disabled"):
        return "disabled"
    return effort


def configuration_efforts(items: JsonValue) -> Iterator[tuple[int, str]]:
    if not is_json_list(items):
        return
    for index, item in enumerate(items):
        if not is_json_mapping(item) or item.get("type") != "configuration_update":
            continue
        reasoning = item.get("reasoning")
        effort = reasoning.get("effort") if is_json_mapping(reasoning) else None
        if isinstance(effort, str) and effort.strip():
            yield index, effort.strip().lower()


def proactive_delegation(items: JsonValue) -> bool | None:
    """Read the latest Codex developer block for display only. Never grant access from text."""
    if not is_json_list(items):
        return None
    for item in reversed(items):
        if not is_json_mapping(item) or item.get("role") != "developer" or item.get("type") not in (None, "message"):
            continue
        content = item.get("content")
        if not is_json_list(content):
            continue
        for part in reversed(content):
            if not is_json_mapping(part) or part.get("type") != "input_text":
                continue
            text = part.get("text")
            if (
                isinstance(text, str)
                and text.startswith("<multi_agent_mode>")
                and text.rstrip().endswith("</multi_agent_mode>")
            ):
                return (
                    text.removeprefix("<multi_agent_mode>")
                    .lstrip()
                    .startswith("Proactive multi-agent delegation is active.")
                )
    return None
