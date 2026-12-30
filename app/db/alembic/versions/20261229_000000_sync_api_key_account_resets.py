"""Add opt-in account quota reset synchronization for API keys."""

import sqlalchemy as sa
from alembic import op

revision = "20261229_000000_sync_api_key_account_resets"
down_revision = "20261227_000000_add_conversation_archive_retention"
branch_labels = None
depends_on = None


def upgrade() -> None:
    inspector = sa.inspect(op.get_bind())
    key_columns = {column["name"] for column in inspector.get_columns("api_keys")}
    limit_columns = {column["name"] for column in inspector.get_columns("api_key_limits")}
    if "sync_account_limit_resets" not in key_columns:
        op.add_column(
            "api_keys",
            sa.Column("sync_account_limit_resets", sa.Boolean(), server_default=sa.false(), nullable=False),
        )
    if "account_reset_sync_after" not in limit_columns:
        op.add_column("api_key_limits", sa.Column("account_reset_sync_after", sa.DateTime(), nullable=True))


def downgrade() -> None:
    op.drop_column("api_key_limits", "account_reset_sync_after")
    op.drop_column("api_keys", "sync_account_limit_resets")
