"""Direct WebSocket recovery for an independent native Lite client resend."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from hashlib import sha256
from typing import cast

from app.core.balancer.types import UpstreamError, UpstreamQuotaRejection
from app.core.clients.proxy import _is_native_codex_request
from app.core.openai.requests import ResponsesRequest
from app.core.types import JsonValue
from app.modules.proxy._service.support import (
    _WebSocketContinuityState,
    _WebSocketLiteHistory,
    _WebSocketQuotaRejection,
    _WebSocketRequestState,
    _WebSocketUpstreamControl,
)
from app.modules.proxy._service.websocket.helpers import (
    _facade,
    _parse_websocket_payload,
    _retire_websocket_continuity_anchor,
    _websocket_completion_fingerprint,
    _websocket_event_error_code,
    _websocket_event_error_payload,
    _websocket_event_error_type,
)
from app.modules.proxy.affinity import (
    _process_session_key_from_headers,
    _sticky_key_from_turn_state_header,
    _thread_id_from_headers,
    _websocket_continuity_key_from_headers,
)
from app.modules.proxy.helpers import _QUOTA_CODES, _RATE_LIMIT_CODES, _normalize_error_code
from app.modules.proxy.lite_handoff import LiteHandoffPrefix, transferred_prefix
from app.modules.proxy.owner_quota import subscription_refusal
from app.modules.proxy.replay_safety import is_retained_response_message, project_native_lite_quota_replay


def native_lite_reconnect_allowed(headers: Mapping[str, str]) -> bool:
    return (
        _is_native_codex_request(headers)
        and _sticky_key_from_turn_state_header(headers) is None
        and not any(key.lower().startswith("x-stainless-") for key in headers)
    )


def empty_prewarm_anchor(
    request: _WebSocketRequestState, response_id: str | None, output: JsonValue
) -> tuple[str, str] | None:
    """Called only for a zero-token prewarm completion. Keep the proof on this socket."""
    if (
        not request.generate_false_prewarm
        or not response_id
        or not request.model
        or request.hard_continuity_anchor
        or request.previous_response_id is not None
        or request.payload_conversation_bound
        or request.input_item_count
        or output != []
    ):
        return None
    body = _parse_websocket_payload(request.request_text or "")
    if (
        not body
        or body.get("generate") is not False
        or body.get("input") != []
        or body.get("instructions") != ""
        or set(body)
        - {
            "type",
            "model",
            "generate",
            "instructions",
            "input",
            "client_metadata",
            "include",
            "parallel_tool_calls",
            "prompt_cache_key",
            "reasoning",
            "service_tier",
            "store",
            "text",
            "tool_choice",
        }
    ):
        return None
    return response_id, request.model


def _extend_history(history: _WebSocketLiteHistory, items: list[JsonValue]) -> _WebSocketLiteHistory:
    # Each step commits to the preceding digest and one canonical item.
    # Fixed-size digests make input and output boundaries immaterial to
    # the client's later flattened resend.
    digest = history.digest
    for item in items:
        item_digest = _websocket_completion_fingerprint([item])
        digest = sha256((digest + item_digest).encode("ascii")).hexdigest()
    return _WebSocketLiteHistory(history.base_count, history.item_count + len(items), digest)


def completed_lite_history(
    state: _WebSocketContinuityState,
    request: _WebSocketRequestState,
    upstream: _WebSocketUpstreamControl,
    output: JsonValue,
) -> _WebSocketLiteHistory | None:
    """Build only a reconnect proof. Never confer replay authority on a client delta."""
    if (
        request.lite_client_input is None
        or not request.responses_lite_model
        or request.proxy_injected_previous_response_id
        or request.file_required_preferred_account
        or request.turn_state_owner_account_id is not None
        or request.require_security_work_authorized
        or request.payload_conversation_bound
        or not isinstance(output, list)
        or not output
    ):
        return None
    previous = request.previous_response_id
    if previous is None or upstream.empty_prewarm == (previous, request.model):
        count, digest = request.lite_client_input
        history = _WebSocketLiteHistory(count, count, digest)
    else:
        if (
            state.lite_history is None
            or state.last_completed_connection_id != upstream.connection_id
            or state.last_completed_response_id != previous
            or state.last_reasoning_model != request.model
        ):
            return None
        body = _parse_websocket_payload(request.request_text or "")
        delta = body.get("input") if body else None
        if not isinstance(delta, list) or len(delta) != request.input_item_count:
            return None
        history = _extend_history(state.lite_history, delta)
    return _extend_history(history, output)


def _turn_fingerprint(metadata: JsonValue) -> str | None:
    if not isinstance(metadata, dict):
        return None
    ids = [metadata.get(key) for key in ("session_id", "thread_id", "turn_id")]
    if not all(isinstance(value, str) and value for value in ids):
        return None
    return _facade()._fingerprint_input_items(ids)


def websocket_subscription_refusal(
    request: _WebSocketRequestState,
    account_id: str,
    event_type: str | None,
    payload: dict[str, JsonValue] | None,
    *,
    now: float,
) -> UpstreamQuotaRejection | None:
    """Recognize a pre-output refusal even on the final, non-retryable dispatch."""
    if (
        request.quota_evidence is None
        or event_type not in {"error", "response.failed"}
        or not request.awaiting_response_created
        or request.response_id is not None
        or request.response_event_count
        or request.upstream_model_output_seen
        or request.downstream_visible
        or request.last_downstream_sequence_number is not None
    ):
        return None
    code = _normalize_error_code(
        _websocket_event_error_code(event_type, payload), _websocket_event_error_type(event_type, payload)
    )
    details = _websocket_event_error_payload(event_type, payload)
    if not details:
        return None
    return subscription_refusal(account_id, code, cast(UpstreamError, details), now=now)


def record_quota_rejection(
    state: _WebSocketContinuityState,
    request: _WebSocketRequestState,
    *,
    connection_id: str,
    account_id: str,
    code: str,
    refusal: UpstreamQuotaRejection | None = None,
) -> None:
    """An owner rejected this explicit delta before creation. Never replay it here."""
    if (
        state.last_completed_connection_id != connection_id
        or state.last_completed_response_id != request.previous_response_id
        or not request.previous_response_id
    ):
        return
    state.quota_rejection = None
    if (
        (code not in _QUOTA_CODES and code not in _RATE_LIMIT_CODES)
        or request.proxy_injected_previous_response_id
        or request.preferred_account_id != account_id
        or request.file_required_preferred_account
        or request.turn_state_owner_account_id is not None
        or request.affinity_policy.codex_session_source == "turn_state"
        or request.require_security_work_authorized
        or request.responses_lite_model != state.last_reasoning_model
        or not request.responses_lite_model
        or request.lite_client_input is None
        or state.lite_history is None
    ):
        return
    body = _parse_websocket_payload(request.request_text or "")
    turn = _turn_fingerprint(body.get("client_metadata")) if body else None
    if turn is not None:
        state.quota_rejection = _WebSocketQuotaRejection(account_id, turn, request.lite_client_input[1], refusal)


def project_quota_reconnect(
    state: _WebSocketContinuityState,
    payload: ResponsesRequest,
    headers: Mapping[str, str],
    *,
    now: float,
    direct_http: bool = False,
) -> list[JsonValue] | None:
    """Verify the independent resend against every linked input and output."""
    rejection = state.quota_rejection
    history = state.lite_history
    if (
        rejection is None
        or (rejection.refusal is not None and not rejection.refusal.is_current(now))
        or history is None
        or payload.previous_response_id is not None
        or payload.conversation is not None
        or state.last_reasoning_model != payload.model
        or not isinstance(payload.input, list)
    ):
        return None
    items = cast(list[JsonValue], payload.input)
    start, end = history.base_count, history.item_count
    if start <= 0 or end <= start or end >= len(items):
        return None
    answer = items[end - 1]
    if (
        not isinstance(answer, dict)
        or not is_retained_response_message(answer)
        or not all(isinstance(item, dict) and item.get("role") == "user" for item in items[end:])
        or _facade()._fingerprint_input_items(items[end:]) != rejection.input_fingerprint
    ):
        return None
    base = _WebSocketLiteHistory(start, start, _facade()._fingerprint_input_items(items[:start]))
    if _extend_history(base, items[start:end]) != history:
        return None

    body = payload.model_dump_for_forwarding()
    metadata = body.get("client_metadata")
    if (
        not isinstance(metadata, dict)
        or metadata.get("thread_id") != _thread_id_from_headers(headers)
        or metadata.get("session_id") != _process_session_key_from_headers(headers)
        or _turn_fingerprint(metadata) != rejection.turn_fingerprint
    ):
        return None
    # This timestamp changes per attempt. Discard it only in the validation copy.
    timing = "x-codex-ws-stream-request-start-ms"
    if direct_http:
        if "type" in body or timing in metadata:
            return None
        return project_native_lite_quota_replay(body)
    if body.pop("type", None) != "response.create":
        return None
    if timing in metadata:
        value = metadata.pop(timing)
        if not isinstance(value, str) or not value.isascii() or not value.isdigit() or not value.strip("0"):
            return None
    return project_native_lite_quota_replay(body)


@dataclass(frozen=True, slots=True)
class HttpQuotaReconnect:
    state: _WebSocketContinuityState
    rejection: _WebSocketQuotaRejection
    prefix: LiteHandoffPrefix
    payload: ResponsesRequest

    def retire_replaced_anchor(self) -> None:
        # A concurrent WebSocket completion may have replaced the evidence
        # while account selection was waiting for admission.
        if self.state.quota_rejection is self.rejection:
            _retire_websocket_continuity_anchor(self.state)


def http_quota_reconnect(
    index: Mapping[tuple[str, str | None], _WebSocketContinuityState],
    payload: ResponsesRequest,
    headers: Mapping[str, str],
    *,
    now: float,
    api_key_id: str | None,
    issued_turn_state: str | None,
) -> HttpQuotaReconnect | None:
    """A client can discover the full resend exceeds its frame limit after reconnect."""
    if not index or not native_lite_reconnect_allowed(headers):
        return None
    key = _websocket_continuity_key_from_headers(headers)
    state = index.get((key, api_key_id)) if key is not None else None
    if state is None or state.quota_rejection is None:
        return None
    items = project_quota_reconnect(state, payload, headers, now=now, direct_http=True)
    if items is None:
        return None
    prefix = transferred_prefix(
        payload, headers, api_key_id=api_key_id, projected_count=len(items), issued_turn_state=issued_turn_state
    )
    if prefix is None:
        return None
    return HttpQuotaReconnect(state, state.quota_rejection, prefix, payload.model_copy(update={"input": items}))
