from __future__ import annotations

import pytest

from tests.integration.test_proxy_websocket_service_tier import (
    _MODEL,
    _WS_URL,
    _publish_catalog,
    _Upstream,
)
from tests.integration.test_proxy_websocket_service_tier import client as client
from tests.integration.test_proxy_websocket_service_tier import connections as connections

pytestmark = pytest.mark.integration


@pytest.mark.parametrize("transport", ["http", "websocket"])
@pytest.mark.parametrize("report", ["done", "terminal"])
@pytest.mark.parametrize("variant", ["message", "tool", "changed", "different-id", "explicit"])
def test_auto_anchor_omits_only_proven_outputs(client, connections, monkeypatch, transport, report, variant):
    client.portal.call(_publish_catalog)
    first = {"role": "user", "content": [{"type": "input_text", "text": "hello"}]}
    new = {"role": "user", "content": [{"type": "input_text", "text": "next"}]}
    if variant in {"message", "explicit"}:
        previous = {
            "type": "message",
            "role": "assistant",
            "id": "m1",
            "status": "completed",
            "content": [{"type": "output_text", "text": "first answer"}],
        }
    else:
        previous = {"type": "function_call", "id": "fc1", "call_id": "c1", "name": "echo", "arguments": "{}"}
        new = {"type": "function_call_output", "call_id": "c1", "output": "result"}
    repeated = dict(previous)
    if variant == "changed":
        repeated["arguments"] = '{"value":1}'
    if variant == "different-id":
        repeated["id"] = "fc2"
        repeated["call_id"] = new["call_id"] = "c2"

    def complete(self):
        output = [previous] if len(self.frames) == 1 else []
        if report == "done" and output:
            self.emit("response.output_item.done", response_id=self.response_id, output_index=0, item=previous)
        self.emit(
            "response.completed",
            response={
                "id": self.response_id,
                "model": _MODEL,
                "status": "completed",
                "output": output if report == "terminal" else [],
                "usage": {"input_tokens": 2, "output_tokens": 1, "total_tokens": 3},
            },
        )

    monkeypatch.setattr(_Upstream, "complete", complete)
    full = [first, repeated, new]
    followup = {"role": "user", "content": [{"type": "input_text", "text": "third"}]}
    turns = [[first], full, [*full, followup]]
    payload = {"model": _MODEL, "instructions": "", "stream": True}

    def body(turn):
        if variant == "explicit" and turn is full:
            return {**payload, "input": turn, "previous_response_id": connections.opened[0].response_id}
        return {**payload, "input": turn}

    if transport == "websocket":
        with client.websocket_connect(_WS_URL, headers={"session-id": "session", "thread-id": "thread"}) as ws:
            for turn in turns:
                ws.send_json({"type": "response.create", **body(turn)})
                for _ in range(10):
                    event = ws.receive_json()
                    assert event["type"] not in ("error", "response.failed")
                    if event["type"] == "response.completed":
                        break
                else:
                    pytest.fail("Missing completion")
    else:
        headers = {"session_id": "session"}
        for turn in turns:
            response = client.post("http://localhost/backend-api/codex/responses", json=body(turn), headers=headers)
            assert response.status_code == 200 and "response.completed" in response.text
            if "x-codex-turn-state" in response.headers:
                headers["x-codex-turn-state"] = response.headers["x-codex-turn-state"]
    frames = [frame for upstream in connections.opened for frame in upstream.frames]
    assert len(frames) == 3
    second = frames[1]
    assert second.get("previous_response_id")
    expected = [new] if variant in {"message", "tool"} else [repeated, new]
    if report == "done" and variant == "different-id":
        # The prior call is still pending. The new ID must not settle it.
        expected.insert(
            0,
            {
                "type": "function_call_output",
                "call_id": "c1",
                "output": "Tool call was not executed because the previous turn was interrupted "
                "before tool output was available.",
            },
        )
    if variant == "explicit":
        assert second["input"] in (full, [repeated, new])
    else:
        assert second["input"] == expected
    assert frames[2]["input"] == ([followup] if frames[2].get("previous_response_id") else [*full, followup])
