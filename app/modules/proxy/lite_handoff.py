"""Remember a transferred client prefix without retaining any conversation content."""

from __future__ import annotations

from collections import OrderedDict
from collections.abc import Mapping
from dataclasses import dataclass
from typing import cast

from app.core.clock import Clock
from app.core.openai.requests import ResponsesRequest
from app.core.types import JsonValue
from app.modules.proxy.affinity import (
    _is_synthesized_turn_state,
    _process_session_key_from_headers,
    _sticky_key_from_turn_state_header,
    _thread_id_from_headers,
)
from app.modules.proxy.continuity import fingerprint_input_items
from app.modules.proxy.replay_safety import project_native_lite_quota_replay

_MAX_SCOPES = 4096
_MAX_AGE_SECONDS = 3600


@dataclass(frozen=True, slots=True)
class LiteHandoffPrefix:
    scope: str
    count: int
    fingerprint: str
    projected_count: int
    issued_turn: str | None


def _scope(payload: ResponsesRequest, headers: Mapping[str, str], api_key_id: str | None) -> str | None:
    metadata = (payload.model_extra or {}).get("client_metadata")
    thread = _thread_id_from_headers(headers)
    session = _process_session_key_from_headers(headers)
    if (
        not thread
        or not session
        or not isinstance(metadata, dict)
        or metadata.get("thread_id") != thread
        or metadata.get("session_id") != session
        or any(name.lower().startswith("x-stainless-") for name in headers)
    ):
        return None
    return fingerprint_input_items([api_key_id, payload.model, thread, session])


def _turn_digest(payload: ResponsesRequest, token: str | None, suffix: list[JsonValue]) -> str | None:
    if not token or not token.startswith("http_turn_") or not _is_synthesized_turn_state(token):
        return None
    metadata = (payload.model_extra or {}).get("client_metadata")
    turn = metadata.get("turn_id") if isinstance(metadata, dict) else None
    return fingerprint_input_items([token, turn, *suffix]) if isinstance(turn, str) and turn else None


def transferred_prefix(
    payload: ResponsesRequest,
    headers: Mapping[str, str],
    *,
    api_key_id: str | None,
    projected_count: int,
    fingerprint: str | None = None,
    issued_turn_state: str | None = None,
) -> LiteHandoffPrefix | None:
    """Capture the original client view only after a successful Lite quota projection."""
    scope = _scope(payload, headers, api_key_id)
    if scope is None or not isinstance(payload.input, list):
        return None
    items = cast(list[JsonValue], payload.input)
    return LiteHandoffPrefix(
        scope,
        len(items),
        fingerprint or fingerprint_input_items(items),
        projected_count,
        _turn_digest(payload, issued_turn_state, []) if _sticky_key_from_turn_state_header(headers) is None else None,
    )


@dataclass(slots=True)
class _Transfer:
    deadline: float
    owner_digest: str
    prefix: LiteHandoffPrefix
    issued_turn: str | None


@dataclass(frozen=True, slots=True)
class LiteDispatch:
    """One request's dispatch copy. This object never enters the cache."""

    transfer: _Transfer
    projected: ResponsesRequest
    next_turn: str | None

    def for_account(self, account_id: str, original: ResponsesRequest) -> ResponsesRequest:
        if fingerprint_input_items([account_id]) != self.transfer.owner_digest:
            return original
        if self.next_turn is not None:
            self.transfer.issued_turn = self.next_turn
        return self.projected


class LiteHandoffCache:
    def __init__(self, clock: Clock) -> None:
        self._clock = clock
        self._entries: OrderedDict[str, _Transfer] = OrderedDict()

    def remember(self, prefix: LiteHandoffPrefix, account_id: str) -> None:
        deadline = self._clock.monotonic() + _MAX_AGE_SECONDS
        self._entries[prefix.scope] = _Transfer(
            deadline, fingerprint_input_items([account_id]), prefix, prefix.issued_turn
        )
        self._entries.move_to_end(prefix.scope)
        if len(self._entries) > _MAX_SCOPES:
            self._entries.popitem(last=False)

    def match_http(
        self,
        payload: ResponsesRequest,
        headers: Mapping[str, str],
        *,
        api_key_id: str | None,
        issued_turn_state: str | None = None,
    ) -> LiteDispatch | None:
        """Verify the original input. This never authorizes a replay."""
        if (
            not self._entries
            or payload.previous_response_id is not None
            or payload.conversation is not None
            or not isinstance(payload.input, list)
        ):
            return None
        scope = _scope(payload, headers, api_key_id)
        if scope is None or scope not in self._entries:
            return None
        transfer = self._entries[scope]
        if self._clock.monotonic() >= transfer.deadline:
            del self._entries[scope]
            return None
        prefix = transfer.prefix
        items = cast(list[JsonValue], payload.input)
        if len(items) < prefix.count:
            return None
        suffix = items[prefix.count :]
        turn_state = _sticky_key_from_turn_state_header(headers)
        if turn_state is not None and (
            transfer.issued_turn is None or _turn_digest(payload, turn_state, suffix) != transfer.issued_turn
        ):
            return None
        if fingerprint_input_items(items[: prefix.count]) != prefix.fingerprint:
            return None
        projected = project_native_lite_quota_replay(payload.model_dump_for_forwarding())
        if projected is None or len(projected) < prefix.projected_count:
            return None
        # The new owner still needs all of its own IDs and reasoning items.
        updated = payload.model_copy(update={"input": projected[: prefix.projected_count] + suffix})
        next_turn = _turn_digest(payload, issued_turn_state, suffix) if turn_state is None else None
        return LiteDispatch(transfer, updated, next_turn)
