"""Record observed Codex modes independently of the wire effort."""

import sqlalchemy as sa
from alembic import op

revision = "20261213_010000_add_request_log_reasoning_mode"
down_revision = "20261213_000000_add_dashboard_prohibit_ultrafast_mode"
branch_labels = None
depends_on = None


def _request_log_columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("request_logs"):
        return set()
    return {column["name"] for column in inspector.get_columns("request_logs")}


def upgrade() -> None:
    columns = _request_log_columns()
    if columns and "reasoning_mode" not in columns:
        op.add_column("request_logs", sa.Column("reasoning_mode", sa.String(16), nullable=True))


def downgrade() -> None:
    if "reasoning_mode" in _request_log_columns():
        op.drop_column("request_logs", "reasoning_mode")
