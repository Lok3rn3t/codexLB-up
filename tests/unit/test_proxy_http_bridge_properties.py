"""Property checks for HTTP bridge installation metadata stamping."""

from __future__ import annotations

import json
from typing import Any

from hypothesis import given, settings
from hypothesis import strategies as st

from app.modules.proxy._service.http_bridge import request_submit as http_bridge_request_submit_module
from tests.unit.hypothesis_strategies import json_values as hypothesis_json_values
from tests.unit.test_proxy_http_bridge import _reference_text_with_account_installation_id

_STAMP_SPLICE_METADATA = st.dictionaries(
    st.text(max_size=12).filter(lambda key: key.lower() not in {"client_metadata", "x-codex-installation-id"}),
    hypothesis_json_values,
    max_size=4,
)
_STAMP_SPLICE_TURN_METADATA = st.one_of(
    st.none(),
    st.just('{"installation_id":"client","turn_id":"t"}'),
    st.just('{"turn_id":"t"}'),
    st.just("not json"),
    st.just("[1]"),
)


@given(
    metadata=_STAMP_SPLICE_METADATA,
    turn_metadata=_STAMP_SPLICE_TURN_METADATA,
    include_client_installation_id=st.booleans(),
    codex_installation_id=st.sampled_from(["account-installation", None, ""]),
    position=st.sampled_from(["first", "middle", "last", "absent"]),
    extra=hypothesis_json_values,
)
@settings(deadline=None, max_examples=300)
def test_http_bridge_installation_stamp_splice_matches_reference_bytes(
    metadata: dict[str, Any],
    turn_metadata: str | None,
    include_client_installation_id: bool,
    codex_installation_id: str | None,
    position: str,
    extra: Any,
) -> None:
    client_metadata = dict(metadata)
    if turn_metadata is not None:
        client_metadata["x-codex-turn-metadata"] = turn_metadata
    if include_client_installation_id:
        client_metadata["x-codex-installation-id"] = "client-installation"
    payload: dict[str, Any] = {}
    if position == "first":
        payload["client_metadata"] = client_metadata
    payload.update({"model": "gpt-5.4", "input": [{"role": "user", "content": "caf\u00e9 \U0001f600"}], "extra": extra})
    if position == "middle":
        payload["client_metadata"] = client_metadata
    payload.update({"reasoning": {"effort": "high"}, "store": False, "type": "response.create"})
    if position == "last":
        payload["client_metadata"] = client_metadata
    text_data = json.dumps(payload, ensure_ascii=True, separators=(",", ":"))

    expected = _reference_text_with_account_installation_id(text_data, codex_installation_id)
    stamped = http_bridge_request_submit_module._text_with_account_installation_id(text_data, codex_installation_id)
    spliced = http_bridge_request_submit_module._splice_account_installation_id(text_data, codex_installation_id)

    assert stamped == expected
    assert http_bridge_request_submit_module._text_with_account_installation_id(stamped, codex_installation_id) == (
        expected
    )
    if position in {"first", "middle"}:
        assert spliced is None
    elif text_data.count('"client_metadata"') == (1 if position == "last" else 0):
        # Trailing or absent top-level key with no look-alike elsewhere: the splice must run.
        assert spliced == expected
        if spliced == text_data:
            assert spliced is text_data
