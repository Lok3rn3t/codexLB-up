"""Bounded proof for removing repeated outputs on a proxy-owned continuation."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass, field

from app.core.types import JsonValue
from app.modules.proxy.replay_safety import is_retained_response_message, normalized_assistant_content

_MAX_OUTPUTS = 128


def completed_output_fingerprint(item: JsonValue) -> bytes | None:
    if not isinstance(item, dict) or item.get("status", "completed") != "completed":
        return None
    kind = item.get("type", "message")
    normalized = {**item, "type": kind}
    if kind == "message":
        content = item.get("content")
        if item.get("role") != "assistant" or not content:
            return None
        # Structured content can carry file citations or other owner state.
        # Keep the same boundary as the full-history reconnect check.
        if isinstance(content, list):
            normalized["content"] = normalized_assistant_content(content)
        if not isinstance(content, str) and not is_retained_response_message(normalized):
            return None
    elif kind in ("function_call", "custom_tool_call", "apply_patch_call"):
        call_id = item.get("call_id")
        if not isinstance(call_id, str) or not call_id.strip():
            return None
    else:
        # Keep opaque state and client tool searches with their results.
        return None
    # Codex can omit the discriminator and empty text decorations. Keep all
    # other fields, especially IDs, arguments and phase, in the equality proof.
    try:
        data = json.dumps(normalized, ensure_ascii=True, sort_keys=True, separators=(",", ":"), allow_nan=False)
    except (ValueError, TypeError, RecursionError):
        return None
    return hashlib.sha256(data.encode("ascii")).digest()


@dataclass(slots=True)
class CompletedOutputs:
    """Collect only digests, never the original message or arguments."""

    _items: list[bytes] = field(default_factory=list)

    def clear(self) -> None:
        self._items.clear()

    def add(self, item: JsonValue) -> None:
        if len(self._items) >= _MAX_OUTPUTS:
            return
        digest = completed_output_fingerprint(item)
        if digest is not None:
            self._items.append(digest)

    def finish(self, response_id: str, output: JsonValue) -> OutputPrefix:
        # A nonempty terminal array is authoritative. Some relays send only
        # item.done events and omit the output array on completion.
        if isinstance(output, list) and output:
            self.clear()
            for item in output[:_MAX_OUTPUTS]:
                self.add(item)
        return OutputPrefix(response_id, tuple(self._items))


@dataclass(frozen=True, slots=True)
class OutputPrefix:
    response_id: str
    items: tuple[bytes, ...]

    def trim(self, response_id: str | None, suffix: list[JsonValue]) -> list[JsonValue]:
        if not self.items or not response_id or self.response_id != response_id:
            return suffix
        # Clients may omit earlier items. Each output may match at most once,
        # in the original order. Never search past new input in the suffix.
        position = 0
        count = 0
        for item in suffix:
            if position == len(self.items) or (digest := completed_output_fingerprint(item)) is None:
                break
            while position < len(self.items) and self.items[position] != digest:
                position += 1
            if position == len(self.items):
                break
            position += 1
            count += 1
        return suffix[count:] if 0 < count < len(suffix) else suffix
