"""Add dashboard retention overrides for local conversation archives."""

import sqlalchemy as sa
from alembic import op

revision = "20261227_000000_add_conversation_archive_retention"
down_revision = "20261216_000000_add_account_reserves_and_expiry"
branch_labels = None
depends_on = None

_COLUMNS = ("conversation_archive_retention_days", "conversation_archive_max_mib")


def _settings_columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("dashboard_settings"):
        return set()
    return {column["name"] for column in inspector.get_columns("dashboard_settings")}


def upgrade() -> None:
    existing = _settings_columns()
    for name in _COLUMNS:
        if existing and name not in existing:
            op.add_column("dashboard_settings", sa.Column(name, sa.Integer(), nullable=True))


def downgrade() -> None:
    existing = _settings_columns()
    for name in reversed(_COLUMNS):
        if name in existing:
            op.drop_column("dashboard_settings", name)
