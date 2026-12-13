"""Index live request sources during the credit migration maintenance window."""

from alembic import op
from sqlalchemy import text

revision = "20261213_030000_index_visible_request_sources"
down_revision = "20261213_020000_scale_api_key_credit_counters"
branch_labels = None
depends_on = None

_NAME = "idx_logs_live_model_source"


def upgrade() -> None:
    # All writers are already stopped for the preceding counter migration.
    # A transactional build cannot leave a new invalid concurrent index.
    op.create_index(
        _NAME,
        "request_logs",
        ["model_source_id", "status"],
        sqlite_where=text("deleted_at IS NULL"),
        postgresql_where=text("deleted_at IS NULL"),
        if_not_exists=True,
    )


def downgrade() -> None:
    op.drop_index(_NAME, table_name="request_logs", if_exists=True)
