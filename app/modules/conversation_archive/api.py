from __future__ import annotations

from datetime import datetime
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query, status
from fastapi.concurrency import run_in_threadpool

from app.core.auth.dashboard_access import Permission
from app.core.auth.dependencies import require_dashboard_permission, set_dashboard_error_format
from app.core.conversation_archive import review_archive
from app.core.retention.archive import MAX_ARCHIVE_MIB, MAX_RETENTION_DAYS, ArchiveLimits
from app.modules.conversation_archive import service
from app.modules.conversation_archive.schemas import (
    ArchiveRetentionPreview,
    ConversationArchiveRecordResponse,
    ConversationArchiveRecordsResponse,
)

router = APIRouter(
    prefix="/api/conversation-archive",
    tags=["dashboard"],
    dependencies=[
        Depends(require_dashboard_permission(Permission.CONVERSATIONS_READ)),
        Depends(set_dashboard_error_format),
    ],
)


@router.get("/retention-preview")
async def preview_archive_retention(
    days: int = Query(ge=0, le=MAX_RETENTION_DAYS),
    max_mib: int = Query(alias="maxMib", ge=0, le=MAX_ARCHIVE_MIB),
) -> ArchiveRetentionPreview:
    try:
        report = await run_in_threadpool(review_archive, ArchiveLimits(days, max_mib))
    except OSError as exc:
        raise HTTPException(status_code=503, detail="Archive directory is unavailable") from exc
    return ArchiveRetentionPreview.model_validate(report, from_attributes=True)


@router.get("/records", response_model=ConversationArchiveRecordsResponse)
async def list_conversation_archive_records(
    file: str | None = Query(default=None, min_length=1),
    limit: int = Query(default=100, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    direction: str | None = Query(default=None),
    kind: str | None = Query(default=None),
    transport: str | None = Query(default=None),
    request_id: str | None = Query(default=None, alias="requestId"),
    requested_at: datetime | None = Query(default=None, alias="requestedAt"),
) -> ConversationArchiveRecordsResponse:
    if file is None and not request_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="file or requestId is required",
        )
    try:
        page = await run_in_threadpool(
            service.read_archive_records,
            filename=file,
            limit=limit,
            offset=offset,
            direction=direction,
            kind=kind,
            transport=transport,
            request_id=request_id,
            requested_at=requested_at,
        )
    except service.ConversationArchiveInvalidFileError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc
    except service.ConversationArchiveNotFoundError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc

    return ConversationArchiveRecordsResponse(
        records=[_record_response(record) for record in page.records],
        total=page.total,
        has_more=page.has_more,
    )


def _record_response(record: dict[str, Any]) -> ConversationArchiveRecordResponse:
    return ConversationArchiveRecordResponse(
        file_name=_optional_str(record.get("_archive_file")),
        timestamp=_parse_timestamp(record.get("timestamp")),
        request_id=_optional_str(record.get("request_id")),
        direction=_optional_str(record.get("direction")),
        kind=_optional_str(record.get("kind")),
        transport=_optional_str(record.get("transport")),
        account_id=_optional_str(record.get("account_id")),
        api_key_id=_optional_str(record.get("api_key_id")),
        method=_optional_str(record.get("method")),
        url=_optional_str(record.get("url")),
        status_code=record.get("status_code") if isinstance(record.get("status_code"), int) else None,
        headers=_headers(record.get("headers")),
        payload=record.get("payload"),
        extra=record.get("extra") if isinstance(record.get("extra"), dict) else None,
    )


def _parse_timestamp(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None


def _optional_str(value: object) -> str | None:
    return value if isinstance(value, str) else None


def _headers(value: object) -> dict[str, str] | None:
    if not isinstance(value, dict):
        return None
    return {str(key): str(item) for key, item in value.items()}
