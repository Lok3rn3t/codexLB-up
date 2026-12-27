from __future__ import annotations

from contextlib import nullcontext
from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.core.clients.proxy import ProxyResponseError
from app.modules.proxy import service as proxy_service


def test_incompatible_admission_handoff_marks_local_pre_dispatch_refusal() -> None:
    """Admission handoff refusal happens before enqueue or send."""
    service = proxy_service.ProxyService(cast(Any, nullcontext()))
    key = proxy_service._HTTPBridgeSessionKey("session_header", "incompatible-handoff", None)
    existing = SimpleNamespace(
        key=key,
        account=SimpleNamespace(id="acct-1"),
        api_key=None,
        request_model="gpt-5.6",
        request_service_tier=None,
        catalog_omission_quota_admission=False,
        closed=True,
        admission_waiter_count=1,
        pending_requests=[],
    )

    with pytest.raises(ProxyResponseError) as exc_info:
        service._recover_http_bridge_incompatible_admission_handoff(
            key,
            existing,
            force_durable_takeover=False,
            original_request_unanchored=False,
            request_model="gpt-5.6",
            api_key=None,
            incoming_turn_state="turn-state-1",
            previous_response_id="resp_prev_1",
            preferred_account_id="acct-2",
            require_preferred_account=True,
            request_service_tier=None,
        )

    assert exc_info.value.status_code == 503
    assert exc_info.value.payload["error"]["code"] == "upstream_unavailable"
    assert exc_info.value.local_pre_dispatch_refusal is True
