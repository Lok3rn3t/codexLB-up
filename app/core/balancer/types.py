from __future__ import annotations

from dataclasses import dataclass
from typing import Literal, TypedDict


@dataclass(frozen=True, slots=True)
class UpstreamQuotaRejection:
    """Account-local subscription rejection observed on the current attempt."""

    account_id: str
    resets_at: int | float | None
    observed_at: float

    def is_current(self, now: float) -> bool:
        # A refusal without a reset can inform a prompt retry but must not outlive
        # it in a retained WebSocket proof. Never publish this expiry as a reset.
        return self.resets_at > now if self.resets_at is not None else 0 <= now - self.observed_at < 60


class UpstreamError(TypedDict, total=False):
    message: str
    resets_at: int | float
    resets_in_seconds: int | float
    ignore_message_retry_after: bool


FailureClass = Literal["rate_limit", "quota", "retryable_transient", "account_unavailable", "non_retryable"]
FailurePhase = Literal["connect", "first_event", "mid_stream"]


class ClassifiedFailure(TypedDict):
    failure_class: FailureClass
    phase: FailurePhase
    error_code: str
    error: UpstreamError
    http_status: int | None
