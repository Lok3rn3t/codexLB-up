from __future__ import annotations

from datetime import date, datetime
from typing import List, Literal

from pydantic import ConfigDict, Field, PrivateAttr, field_validator

from app.modules.shared.schemas import DashboardModel, TokenUsageCoverage
from app.modules.usage.reserves import ReserveBlock, ReserveWindow


class UsageTrendPoint(DashboardModel):
    t: datetime
    v: float


class AccountUsageTrend(DashboardModel):
    primary: list[UsageTrendPoint] = Field(default_factory=list)
    secondary: list[UsageTrendPoint] = Field(default_factory=list)
    secondary_scheduled: list[UsageTrendPoint] = Field(default_factory=list)


class AccountUsage(DashboardModel):
    primary_remaining_percent: float | None = None
    secondary_remaining_percent: float | None = None
    monthly_remaining_percent: float | None = None


class AccountRequestUsage(DashboardModel):
    request_count: int = 0
    total_tokens: int = 0
    cached_input_tokens: int = 0
    total_cost_usd: float = 0.0
    token_usage: TokenUsageCoverage = Field(default_factory=TokenUsageCoverage)


class AccountUsageResetCredits(DashboardModel):
    available_count: int = Field(ge=0)


class AccountUsageResetCreditsResponse(DashboardModel):
    account_id: str
    rate_limit_reset_credits: AccountUsageResetCredits


class AccountTokenStatus(DashboardModel):
    expires_at: datetime | None = None
    state: str | None = None


class AccountAuthStatus(DashboardModel):
    access: AccountTokenStatus | None = None
    refresh: AccountTokenStatus | None = None
    id_token: AccountTokenStatus | None = None


class AccountLimitWarmupStatus(DashboardModel):
    window: str
    reset_at: int
    status: str
    model: str
    attempted_at: datetime
    completed_at: datetime | None = None
    error_code: str | None = None
    error_message: str | None = None


class AccountAdditionalWindow(DashboardModel):
    used_percent: float
    reset_at: int | None = None
    window_minutes: int | None = None


class AccountAdditionalQuota(DashboardModel):
    quota_key: str | None = None
    limit_name: str
    metered_feature: str
    display_label: str | None = None
    routing_policy: str = Field(default="inherit", pattern=r"^(inherit|normal|burn_first|preserve)$")
    primary_window: AccountAdditionalWindow | None = None
    secondary_window: AccountAdditionalWindow | None = None


class AccountSummary(DashboardModel):
    account_id: str
    chatgpt_account_id: str | None = None
    email: str
    alias: str | None = None
    display_name: str
    subscription_expires_on: date | None = None
    reserve_primary_percent: int = 0
    reserve_secondary_percent: int = 0
    reserve_block: ReserveBlock | None = None
    reserve_unavailable_windows: list[ReserveWindow] = Field(default_factory=list)
    configured_status: str | None = None
    routing_block: (
        Literal["paused", "deactivated", "reauth_required", "rate_limited", "quota_exceeded", "reserve", "cooldown"]
        | None
    ) = None
    routing_blocked_until: datetime | None = None
    routing_deprioritized_until: datetime | None = None
    routing_deprioritized_reason: Literal["burst", "overload", "errors"] | None = None
    workspace_id: str | None = None
    workspace_label: str | None = None
    seat_type: str | None = None
    plan_type: str
    routing_policy: str = Field(default="normal", pattern=r"^(normal|burn_first|preserve)$")
    status: str
    security_work_authorized: bool = False
    usage: AccountUsage | None = None
    reset_at_primary: datetime | None = None
    reset_at_secondary: datetime | None = None
    reset_at_monthly: datetime | None = None
    window_minutes_primary: int | None = None
    window_minutes_secondary: int | None = None
    window_minutes_monthly: int | None = None
    last_refresh_at: datetime | None = None
    usage_refreshed_at: datetime | None = Field(default=None, exclude=True)
    capacity_credits_primary: float | None = None
    remaining_credits_primary: float | None = None
    capacity_credits_secondary: float | None = None
    remaining_credits_secondary: float | None = None
    capacity_credits_monthly: float | None = None
    remaining_credits_monthly: float | None = None
    request_usage: AccountRequestUsage | None = None
    additional_quotas: list[AccountAdditionalQuota] = Field(default_factory=list)
    credits_has: bool | None = None
    credits_unlimited: bool | None = None
    credits_balance: float | None = None
    deactivation_reason: str | None = None
    auth: AccountAuthStatus | None = None
    limit_warmup_enabled: bool = False
    limit_warmup: AccountLimitWarmupStatus | None = None
    # True when another account row in the same response shares this real email,
    # ChatGPT account identity, and workspace slot.
    # Operators see this after a token-invalidation cascade where re-adding
    # via OAuth creates a side-by-side row with a fresh refresh token; the
    # older row keeps a revoked token and keeps generating 401s through the
    # load balancer. Flagging the dupes in /accounts lets the dashboard
    # surface a "delete older" action without requiring the operator to
    # group rows by email themselves. See codex-lb #787 (B).
    is_email_duplicate: bool = False
    # Banked rate-limit reset credits from the in-memory snapshot when cached,
    # otherwise the latest persisted primary usage_history count from /wham/usage.
    available_reset_credits: int = 0
    reset_credit_nearest_expires_at: datetime | None = None


class AccountsResponse(DashboardModel):
    accounts: List[AccountSummary] = Field(default_factory=list)


class AccountImportResponse(DashboardModel):
    account_id: str
    email: str
    workspace_id: str | None = None
    workspace_label: str | None = None
    seat_type: str | None = None
    plan_type: str
    status: str


class OpenCodeOAuthAuth(DashboardModel):
    type: str = "oauth"
    refresh: str
    access: str
    expires: int = Field(ge=0)
    account_id: str | None = None


class OpenCodeAuthJson(DashboardModel):
    openai: OpenCodeOAuthAuth


class AccountOpenCodeAuthExportAccount(DashboardModel):
    account_id: str
    chatgpt_account_id: str | None = None
    email: str


class AccountUpdateRequest(DashboardModel):
    security_work_authorized: bool | None = None
    subscription_expires_on: date | None = None
    reserve_primary_percent: int = Field(default=0, ge=0, le=100, strict=True)
    reserve_secondary_percent: int = Field(default=0, ge=0, le=100, strict=True)

    @field_validator("subscription_expires_on", mode="before")
    @classmethod
    def validate_subscription_date(cls, value: str | date | None) -> date | None:
        if value is None or type(value) is date:
            return value
        if not isinstance(value, str) or len(value) != 10 or date.fromisoformat(value).isoformat() != value:
            raise ValueError("Use a calendar date in YYYY-MM-DD format")
        return date.fromisoformat(value)


class AccountUpdateResponse(DashboardModel):
    status: str


class AccountPauseResponse(DashboardModel):
    status: str


class AccountReactivateResponse(DashboardModel):
    status: str


class AccountLimitWarmupUpdateRequest(DashboardModel):
    enabled: bool


class AccountLimitWarmupUpdateResponse(DashboardModel):
    status: str
    enabled: bool


class AccountRoutingPolicyUpdateRequest(DashboardModel):
    routing_policy: str = Field(pattern=r"^(normal|burn_first|preserve)$")


class AccountRoutingPolicyUpdateResponse(DashboardModel):
    account_id: str
    routing_policy: str


class AccountDeleteResponse(DashboardModel):
    status: str


class AccountDiagnosticRequest(DashboardModel):
    model_config = ConfigDict(extra="forbid", strict=True)

    model: str = Field(min_length=1, max_length=128)
    service_tier: Literal["priority", "ultrafast"] | None = None
    confirm_usage: bool

    @field_validator("confirm_usage")
    @classmethod
    def require_confirmation(cls, value: bool) -> bool:
        if not value:
            raise ValueError("Confirm quota use before running the diagnostic")
        return value


DiagnosticOutcome = Literal[
    "completed", "failed", "incomplete", "timeout", "stream_limit", "http_error", "transport_error", "route_error"
]


class AccountDiagnosticResponse(DashboardModel):
    outcome: DiagnosticOutcome
    model: str
    requested_service_tier: str | None
    actual_service_tier: str | None = None
    http_status: int | None = None
    elapsed_ms: int = 0
    first_event_ms: int | None = None
    response_created_ms: int | None = None


class AccountProbeRequest(DashboardModel):
    model: str | None = Field(
        default=None,
        description=(
            "Optional model slug for the probe request. Defaults to the service's configured fallback when omitted."
        ),
    )


class AccountProbeResponse(DashboardModel):
    _usage_refresh_fetch_succeeded: bool | None = PrivateAttr(default=None)

    status: str
    account_id: str
    probe_status_code: int
    primary_used_percent_before: float | None = None
    primary_used_percent_after: float | None = None
    secondary_used_percent_before: float | None = None
    secondary_used_percent_after: float | None = None
    account_status_before: str
    account_status_after: str

    def usage_refresh_ready_for_probe_settlement(self) -> bool:
        return self._usage_refresh_fetch_succeeded is True


class AccountUsageResetConsumeRequest(DashboardModel):
    redeem_request_id: str | None = None

    @field_validator("redeem_request_id")
    @classmethod
    def normalize_redeem_request_id(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip()
        if not normalized:
            raise ValueError("redeem_request_id must not be empty")
        return normalized


class AccountUsageResetConsumeResponse(DashboardModel):
    status: str
    account_id: str
    code: str
    windows_reset: int = 0
    usage_written: bool
    primary_used_percent_before: float | None = None
    primary_used_percent_after: float | None = None
    secondary_used_percent_before: float | None = None
    secondary_used_percent_after: float | None = None
    account_status_before: str
    account_status_after: str


class AccountTrendsResponse(DashboardModel):
    account_id: str
    primary: list[UsageTrendPoint] = Field(default_factory=list)
    secondary: list[UsageTrendPoint] = Field(default_factory=list)
    secondary_scheduled: list[UsageTrendPoint] = Field(default_factory=list)


class CodexAuthTokens(DashboardModel):
    id_token: str = Field(serialization_alias="id_token", validation_alias="id_token")
    access_token: str = Field(serialization_alias="access_token", validation_alias="access_token")
    refresh_token: str = Field(serialization_alias="refresh_token", validation_alias="refresh_token")
    account_id: str | None = Field(
        default=None,
        serialization_alias="account_id",
        validation_alias="account_id",
    )


class CodexAuthJson(DashboardModel):
    auth_mode: str = Field(default="chatgpt", serialization_alias="auth_mode", validation_alias="auth_mode")
    openai_api_key: str | None = Field(
        default=None,
        serialization_alias="OPENAI_API_KEY",
        validation_alias="OPENAI_API_KEY",
    )
    tokens: CodexAuthTokens
    last_refresh: str = Field(serialization_alias="last_refresh", validation_alias="last_refresh")


class AccountAuthExportTokens(DashboardModel):
    id_token: str
    access_token: str
    refresh_token: str
    expires_at_ms: int = Field(ge=0)


class AccountAuthExportResponse(DashboardModel):
    filename: str
    account: AccountOpenCodeAuthExportAccount
    tokens: AccountAuthExportTokens
    codex_auth_json: CodexAuthJson
    opencode_auth_json: OpenCodeAuthJson


class AccountAliasRequest(DashboardModel):
    alias: str | None = Field(default=None, max_length=255)


class AccountAliasResponse(DashboardModel):
    account_id: str
    alias: str | None = None
