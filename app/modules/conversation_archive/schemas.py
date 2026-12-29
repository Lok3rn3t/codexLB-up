from __future__ import annotations

from datetime import datetime
from typing import Any

from app.modules.shared.schemas import DashboardModel


class ArchiveRetentionPreview(DashboardModel):
    total_files: int
    total_bytes: int
    removed_files: int
    removed_bytes: int
    errors: int


class ConversationArchiveRecordResponse(DashboardModel):
    file_name: str | None = None
    timestamp: datetime | None
    request_id: str | None
    direction: str | None
    kind: str | None
    transport: str | None
    account_id: str | None
    api_key_id: str | None = None
    method: str | None
    url: str | None
    status_code: int | None
    headers: dict[str, str] | None
    payload: Any
    extra: dict[str, Any] | None = None


class ConversationArchiveRecordsResponse(DashboardModel):
    records: list[ConversationArchiveRecordResponse]
    total: int
    has_more: bool
