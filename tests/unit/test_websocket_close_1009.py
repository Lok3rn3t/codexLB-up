from __future__ import annotations

import pytest

from app.core.clients.proxy_websocket import is_upstream_message_too_big_close_code
from app.modules.proxy._service.streaming.helpers import _classify_upstream_close

pytestmark = pytest.mark.unit


@pytest.mark.parametrize(
    ("code", "events", "expected"),
    [
        (1009, 0, "payload_too_large"),
        (1009, 3, "payload_too_large"),
        (1000, 0, "clean"),
        (1000, 3, "transient"),
        (1006, 0, "transient"),
        (1006, 3, "transient"),
        (1008, 0, "transient"),
        (1008, 3, "transient"),
        (1011, 0, "transient"),
        (1011, 3, "transient"),
        (None, 0, "transient"),
        (None, 3, "transient"),
    ],
)
def test_only_close_1009_changes_classification(code: int | None, events: int, expected: str) -> None:
    assert is_upstream_message_too_big_close_code(code) is (code == 1009)
    assert _classify_upstream_close(code, response_events_seen=events) == expected
