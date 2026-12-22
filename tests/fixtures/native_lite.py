"""A synthetic two-turn request matching the Codex 0.179.0 Lite format."""

from __future__ import annotations


def native_lite_code_mode_turn():
    payload = native_lite_turn()
    items = payload["input"]
    items[0]["tools"][0]["tools"].extend(
        [{"type": "custom", "name": "exec"}, {"type": "function", "name": "wait", "parameters": {}}]
    )
    items[4:4] = [
        {
            "type": "custom_tool_call",
            "namespace": "functions",
            "name": "exec",
            "call_id": "call_fixture",
            "input": "yield_control(); text('fixture')",
        },
        {"type": "custom_tool_call_output", "call_id": "call_fixture", "output": "Script running with cell ID 1"},
        {
            "type": "function_call",
            "namespace": "functions",
            "name": "wait",
            "call_id": "call_wait",
            "arguments": '{"cell_id":"1"}',
        },
        {
            "type": "function_call_output",
            "call_id": "call_wait",
            "output": [{"type": "input_text", "text": "fixture"}],
        },
    ]
    return payload


def native_lite_turn():
    return {
        "model": "gpt-6-astra",
        "instructions": "",
        "stream": True,
        "reasoning": {"effort": "xhigh", "context": "all_turns"},
        "client_metadata": {
            "originator": "codex_exec",
            "thread_id": "12345678-1234-4000-8000-012345678901",
            "session_id": "12345678-1234-4000-8000-012345678902",
            "turn_id": "12345678-1234-4000-8000-012345678903",
            "root_turn_id": "12345678-1234-4000-8000-012345678903",
            "x-codex-turn-metadata": "{}",
        },
        "input": [
            {
                "id": "at_tools",
                "role": "developer",
                "type": "additional_tools",
                "tools": [
                    {
                        "type": "namespace",
                        "name": "functions",
                        "tools": [{"type": "function", "name": "echo", "parameters": {}, "defer_loading": False}],
                    }
                ],
            },
            {
                "type": "message",
                "role": "developer",
                "id": "msg_d1",
                "content": [{"type": "input_text", "text": "Base"}],
            },
            {
                "type": "message",
                "role": "developer",
                "id": "msg_d2",
                "content": [{"type": "input_text", "text": "Guide"}],
            },
            {"type": "message", "role": "user", "id": "msg_u", "content": [{"type": "input_text", "text": "First"}]},
            {
                "type": "message",
                "role": "assistant",
                "id": "msg_a",
                "status": "completed",
                "content": [{"type": "output_text", "text": "Answer"}],
            },
            {
                "type": "message",
                "role": "user",
                "id": "msg_next",
                "content": [
                    {"type": "input_text", "text": "Next"},
                    {"type": "input_image", "image_url": "data:image/png;base64,YQ=="},
                ],
            },
        ],
    }
