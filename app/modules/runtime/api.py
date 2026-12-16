from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Response

from app.core.auth.dashboard_access import DashboardPrincipal, Permission
from app.core.auth.dependencies import (
    require_dashboard_permission,
    set_dashboard_error_format,
    validate_dashboard_session,
)
from app.modules.runtime.schemas import RuntimeVersionResponse
from app.modules.runtime.service import get_runtime_version_service
from app.modules.runtime.updates import update_status
from app.updater.protocol import Check, Cleanup, Install, Policy, Rollback, Status

router = APIRouter(
    prefix="/api/runtime",
    tags=["runtime"],
    dependencies=[Depends(validate_dashboard_session), Depends(set_dashboard_error_format)],
)


@router.get("/version", response_model=RuntimeVersionResponse)
async def get_runtime_version() -> RuntimeVersionResponse:
    return await get_runtime_version_service().get_version_status()


Operator = Annotated[DashboardPrincipal, Depends(require_dashboard_permission(Permission.SECURITY_WRITE))]


@router.get("/updates")
async def deployment_updates(principal: Operator, response: Response) -> Status:
    response.headers["Cache-Control"] = "no-store"
    return await update_status(principal)


@router.post("/updates/check")
async def check_updates(principal: Operator, payload: Check) -> Status:
    return await update_status(principal, payload)


@router.put("/updates/policy")
async def set_update_policy(principal: Operator, payload: Policy) -> Status:
    return await update_status(principal, payload)


@router.post("/updates/install")
async def install_update(principal: Operator, payload: Install) -> Status:
    return await update_status(principal, payload)


@router.post("/updates/rollback")
async def rollback_update(principal: Operator, payload: Rollback) -> Status:
    return await update_status(principal, payload)


@router.post("/updates/cleanup")
async def clean_updates(principal: Operator, payload: Cleanup) -> Status:
    return await update_status(principal, payload)
