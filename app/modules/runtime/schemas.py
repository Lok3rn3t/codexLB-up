from __future__ import annotations

from datetime import datetime

from app.modules.shared.schemas import DashboardModel

RELEASE_REPOSITORY = "Lok3rn3t/codexLB-up"
LATEST_RELEASE_PAGE_URL = f"https://github.com/{RELEASE_REPOSITORY}/releases/latest"


class RuntimeVersionResponse(DashboardModel):
    current_version: str
    latest_version: str | None = None
    update_available: bool = False
    checked_at: datetime
    source: str | None = None
    release_url: str = LATEST_RELEASE_PAGE_URL
