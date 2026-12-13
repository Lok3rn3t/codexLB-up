"""The upstream protocol is retained for compatibility but disabled in this fork."""

from typing import Final

from app.modules.telemetry.snapshot import TelemetrySnapshotBuilder

__all__ = ["TelemetrySnapshotBuilder"]

# A build policy, independent of environment variables and saved consent.
AVAILABLE: Final[bool] = False
