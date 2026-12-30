"""Short-lived evidence for native bridge retries. Never store a transcript."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from app.core.clock import Clock
from app.core.openai.requests import ResponsesRequest
from app.core.types import JsonValue
from app.modules.proxy.affinity import (
    _CODEX_PROCESS_SESSION_HEADERS,
    _is_synthesized_turn_state,
    _process_session_key_from_headers,
    _sticky_key_from_turn_state_header,
    _thread_id_from_headers,
)
from app.modules.proxy.completed_outputs import completed_output_fingerprint
from app.modules.proxy.continuity import fingerprint_input_items, is_http_bridge_account_neutral_replay
from app.modules.proxy.durable_bridge_coordinator import DurableBridgeLookup
from app.modules.proxy.replay_safety import project_codex_bridge_history

_MAX_TURNS = 4096
_MAX_AGE_SECONDS = 3600
_MAX_OUTPUTS = 128
_LOCAL_CALLS = ("function_call", "custom_tool_call", "apply_patch_call")


def native_bridge_scope(payload: ResponsesRequest, headers: Mapping[str, str], api_key_id: str | None) -> str | None:
    thread = _thread_id_from_headers(headers)
    session = _process_session_key_from_headers(headers)
    turn = _sticky_key_from_turn_state_header(headers)
    if not thread or not session or payload.conversation or (turn and not _is_synthesized_turn_state(turn)):
        return None
    if any(
        value.strip() and value.strip() != session
        for name, value in headers.items()
        if name.lower() in _CODEX_PROCESS_SESSION_HEADERS
    ):
        return None
    metadata = (payload.model_extra or {}).get("client_metadata")
    if isinstance(metadata, dict) and (
        metadata.get("thread_id", thread) != thread or metadata.get("session_id", session) != session
    ):
        return None
    return fingerprint_input_items([api_key_id, payload.model, thread, session])


@dataclass(frozen=True, slots=True)
class CodexBridgePrefix:
    scope: str
    count: int
    fingerprint: str


@dataclass(frozen=True, slots=True)
class _TransferredTurn:
    deadline: float
    prefix: CodexBridgePrefix
    projected_fingerprint: str
    answer: str
    replay_key: str
    owner: str

    def matches_owner(self, lookup: DurableBridgeLookup | None, previous_response_id: str | None) -> bool:
        return bool(
            lookup
            and lookup.canonical_key == self.replay_key
            and is_http_bridge_account_neutral_replay(kind=lookup.canonical_kind, key=lookup.canonical_key)
            and lookup.latest_response_id
            and previous_response_id in (None, lookup.latest_response_id)
            and fingerprint_input_items([lookup.session_id, lookup.account_id]) == self.owner
        )


def _answer_end(items: list[JsonValue], start: int, expected: str) -> int | None:
    end = start
    for item in items[start:]:
        if not isinstance(item, dict) or (
            item.get("role") != "assistant" and item.get("type") not in ("reasoning", *_LOCAL_CALLS)
        ):
            break
        end += 1
    if end >= len(items) or _output_digest(items[start:end]) != expected:
        return None
    return end


def _output_digest(items: list[JsonValue]) -> str | None:
    """Compare every completed output, tolerating only empty text decorations."""
    if not items or len(items) > _MAX_OUTPUTS:
        return None
    visible: list[JsonValue] = []
    last_phase = None
    has_calls = False
    has_text = False
    for item in items:
        if not isinstance(item, dict) or item.get("status", "completed") != "completed":
            return None
        if item.get("type") == "reasoning":
            continue
        if item.get("type") in _LOCAL_CALLS:
            has_calls = True
        elif item.get("role") == "assistant" and isinstance(item.get("content"), list):
            has_text = True
        else:
            return None
        digest = completed_output_fingerprint(item)
        if digest is None:
            return None
        visible.append(digest.hex())
        last_phase = item.get("phase")
    if not visible or last_phase == "commentary" or (has_text and has_calls):
        return None
    return fingerprint_input_items(visible)


class CodexBridgeHistory:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._entries: OrderedDict[str, tuple[float, str]] = OrderedDict()
        self._transfers: OrderedDict[str, _TransferredTurn] = OrderedDict()

    def remember(
        self,
        *,
        session_id: str | None,
        account_id: str,
        scope: str,
        response_id: str,
        input_fingerprint: str | None,
        output: JsonValue,
        prefix: CodexBridgePrefix | None,
        session_kind: str,
        session_key: str,
    ) -> None:
        if not session_id or not input_fingerprint:
            return
        key = fingerprint_input_items([session_id, account_id, scope, response_id, input_fingerprint])
        self._entries.pop(key, None)
        digest = _output_digest(output) if isinstance(output, list) else None
        if digest is None:
            return
        deadline = self._clock.monotonic() + _MAX_AGE_SECONDS
        self._entries[key] = (deadline, digest)
        if len(self._entries) > _MAX_TURNS:
            self._entries.popitem(last=False)
        if (
            prefix
            and prefix.scope == scope
            and is_http_bridge_account_neutral_replay(kind=session_kind, key=session_key)
        ):
            self._transfers[prefix.scope] = _TransferredTurn(
                deadline,
                prefix,
                input_fingerprint,
                digest,
                session_key,
                fingerprint_input_items([session_id, account_id]),
            )
            self._transfers.move_to_end(prefix.scope)
            if len(self._transfers) > _MAX_TURNS:
                self._transfers.popitem(last=False)

    def resume(self, scope: str | None, payload: ResponsesRequest) -> tuple[_TransferredTurn, ResponsesRequest] | None:
        """Rebuild only the prefix that the replacement already accepted."""
        if not scope or not isinstance(payload.input, list) or payload.conversation:
            return None
        transfer = self._transfers.get(scope)
        if not transfer:
            return None
        if self._clock.monotonic() >= transfer.deadline:
            del self._transfers[scope]
            return None
        items = cast(list[JsonValue], payload.input)
        count = transfer.prefix.count
        if len(items) <= count or fingerprint_input_items(items[:count]) != transfer.prefix.fingerprint:
            return None
        if _answer_end(items, count, transfer.answer) is None:
            return None
        previous: list[JsonValue] = [
            {k: v for k, v in item.items() if k != "id"}
            for item in items[:count]
            if isinstance(item, dict) and item.get("type") != "reasoning"
        ]
        if fingerprint_input_items(previous) != transfer.projected_fingerprint:
            return None
        return transfer, payload.model_copy(update={"input": previous + items[count:]})

    def project(
        self,
        payload: ResponsesRequest,
        lookup: DurableBridgeLookup,
        *,
        scope: str,
    ) -> ResponsesRequest | None:
        """Called only after checking the original, unmodified durable input prefix."""
        count = lookup.latest_input_item_count
        if (
            count is None
            or count <= 0
            or not lookup.account_id
            or not lookup.latest_response_id
            or not lookup.latest_input_full_fingerprint
            or lookup.model != payload.model
            or lookup.latest_pending_tool_calls is None
            or payload.conversation
            or payload.previous_response_id not in (None, lookup.latest_response_id)
            or not isinstance(payload.input, list)
        ):
            return None
        key = fingerprint_input_items(
            [
                lookup.session_id,
                lookup.account_id,
                scope,
                lookup.latest_response_id,
                lookup.latest_input_full_fingerprint,
            ]
        )
        entry = self._entries.get(key)
        if entry is None:
            return None
        if self._clock.monotonic() >= entry[0]:
            del self._entries[key]
            return None
        items = cast(list[JsonValue], payload.input)
        end = _answer_end(items, count, entry[1])
        if end is None:
            return None
        # Only an exact response-bound manifest can substitute for a prior
        # answer and new user input. Each result must then close one call.
        if not lookup.latest_pending_tool_calls and not any(
            isinstance(item, dict) and item.get("role") == "user" for item in items[end:]
        ):
            return None
        fresh = payload.model_copy(update={"previous_response_id": None})
        projected = project_codex_bridge_history(
            fresh.model_dump_for_forwarding(), new_input_at=end, pending_tool_calls=lookup.latest_pending_tool_calls
        )
        return fresh.model_copy(update={"input": projected}) if projected is not None else None
