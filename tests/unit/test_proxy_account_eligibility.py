from __future__ import annotations

import base64
import json
from datetime import datetime
from types import SimpleNamespace
from typing import Any, cast

import pytest

from app.core.balancer import PERMANENT_FAILURE_CODES, AccountState, select_account
from app.core.balancer.logic import effective_forced_refresh_permanent_code
from app.core.crypto import TokenEncryptor
from app.db.models import Account, AccountStatus
from app.modules.proxy._service.http_bridge.helpers import _http_bridge_session_account_active
from app.modules.proxy.account_eligibility import stored_access_token_expires_at
from app.modules.proxy.load_balancer import _build_states

pytestmark = pytest.mark.unit


def _jwt(*, expires_at: int) -> str:
    def encode(payload: dict[str, object]) -> str:
        raw = json.dumps(payload, separators=(",", ":")).encode()
        return base64.urlsafe_b64encode(raw).rstrip(b"=").decode()

    return f"{encode({'alg': 'none'})}.{encode({'exp': expires_at})}."


def test_stored_access_token_expiry_is_derived_from_encrypted_jwt() -> None:
    encryptor = TokenEncryptor()

    expires_at = stored_access_token_expires_at(
        encryptor.encrypt(_jwt(expires_at=1_700_000_123)),
        encryptor,
    )

    assert expires_at == 1_700_000_123.0


def test_build_states_carries_reauth_access_token_expiry() -> None:
    encryptor = TokenEncryptor()
    account = Account(
        id="reauth",
        chatgpt_account_id="chatgpt-reauth",
        email="reauth@example.com",
        plan_type="plus",
        access_token_encrypted=encryptor.encrypt(_jwt(expires_at=1_700_000_123)),
        refresh_token_encrypted=encryptor.encrypt("refresh"),
        id_token_encrypted=encryptor.encrypt("id"),
        last_refresh=datetime(2026, 1, 1),
        status=AccountStatus.REAUTH_REQUIRED,
    )

    states, _ = _build_states(
        accounts=[account],
        latest_primary={},
        latest_secondary={},
        latest_monthly={},
        runtime={},
        encryptor=encryptor,
    )

    assert states[0].access_token_expires_at == 1_700_000_123.0


def test_selection_skips_expired_reauth_account() -> None:
    now = 1_700_000_000.0
    states = [
        AccountState(
            "expired",
            AccountStatus.REAUTH_REQUIRED,
            used_percent=1.0,
            access_token_expires_at=now,
        ),
        AccountState("active", AccountStatus.ACTIVE, used_percent=50.0),
    ]

    result = select_account(states, now=now, routing_strategy="usage_weighted")

    assert result.account is not None
    assert result.account.account_id == "active"


def test_all_expired_reauth_accounts_report_reauthentication() -> None:
    now = 1_700_000_000.0
    states = [
        AccountState(
            "expired-a",
            AccountStatus.REAUTH_REQUIRED,
            access_token_expires_at=now - 1,
        ),
        AccountState(
            "expired-b",
            AccountStatus.REAUTH_REQUIRED,
            access_token_expires_at=now,
        ),
    ]

    result = select_account(states, now=now)

    assert result.account is None
    assert result.error_message == "All accounts require re-authentication"


def test_http_bridge_rejects_expired_reauth_session() -> None:
    session = SimpleNamespace(
        account=SimpleNamespace(
            id="expired-bridge-owner",
            status=AccountStatus.REAUTH_REQUIRED,
        ),
        access_token_expires_at=0.0,
    )

    assert not _http_bridge_session_account_active(cast(Any, session))


@pytest.mark.parametrize("code", ["token_expired", "token_revoked", "token_invalidated", "account_auth_invalidated"])
def test_provider_rejection_overrides_future_expiry_and_permanent_refresh_warning(code: str) -> None:
    now = 1_700_000_000.0
    reason = PERMANENT_FAILURE_CODES[code]
    candidate = AccountState(
        "rejected",
        AccountStatus.REAUTH_REQUIRED,
        access_token_expires_at=now + 3600,
        deactivation_reason=reason,
    )
    selected = select_account([candidate], now=now, hard_owner_pool=True)
    assert selected.account is None
    assert selected.error_message == "All accounts require re-authentication"
    bridge = SimpleNamespace(
        account=SimpleNamespace(id="rejected", status=candidate.status, deactivation_reason=reason),
        access_token_expires_at=4_102_444_800,
    )
    assert not _http_bridge_session_account_active(cast(Any, bridge))
    assert effective_forced_refresh_permanent_code("invalid_grant", upstream_error_code=code) == code
    assert effective_forced_refresh_permanent_code("account_deleted", upstream_error_code=code) == "account_deleted"


def test_unspecified_401_preserves_refresh_warning() -> None:
    assert (
        effective_forced_refresh_permanent_code("invalid_grant", upstream_error_code="invalid_api_key")
        == "invalid_grant"
    )
