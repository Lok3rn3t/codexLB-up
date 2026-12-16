"""Persist the optional standard quota ceiling on each account."""

import sqlalchemy as sa
from alembic import op

revision = "20261216_000000_add_account_quota_limit"
down_revision = "20261213_030000_index_visible_request_sources"
branch_labels = None
depends_on = None


def upgrade() -> None:
    if "quota_limit_percent" not in {column["name"] for column in sa.inspect(op.get_bind()).get_columns("accounts")}:
        op.add_column("accounts", sa.Column("quota_limit_percent", sa.Float(), nullable=True))


def downgrade() -> None:
    op.drop_column("accounts", "quota_limit_percent")
