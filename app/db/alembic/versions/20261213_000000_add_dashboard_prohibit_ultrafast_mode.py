"""Add an independent dashboard control for Ultrafast requests."""

import sqlalchemy as sa
from alembic import op

revision = "20261213_000000_add_dashboard_prohibit_ultrafast_mode"
down_revision = "20260918_000000_merge_scim_and_overflow_heads"
branch_labels = None
depends_on = None


def _dashboard_columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("dashboard_settings"):
        return set()
    return {column["name"] for column in inspector.get_columns("dashboard_settings")}


def upgrade() -> None:
    columns = _dashboard_columns()
    if not columns or "prohibit_ultrafast_mode" in columns:
        return
    op.add_column(
        "dashboard_settings",
        sa.Column("prohibit_ultrafast_mode", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    if "prohibit_ultrafast_mode" not in _dashboard_columns():
        return
    with op.batch_alter_table("dashboard_settings") as batch_op:
        batch_op.drop_column("prohibit_ultrafast_mode")
