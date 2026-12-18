"""Allow personal quota reserves and a manual subscription end date."""

import sqlalchemy as sa
from alembic import op

revision = "20261216_000000_add_account_reserves_and_expiry"
down_revision = "20261213_030000_index_visible_request_sources"
branch_labels = None
depends_on = None


def _account_columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    if not inspector.has_table("accounts"):
        return set()
    return {column["name"] for column in inspector.get_columns("accounts")}


def upgrade() -> None:
    current = _account_columns()
    if not current:
        return
    if "subscription_expires_on" not in current:
        op.add_column("accounts", sa.Column("subscription_expires_on", sa.Date(), nullable=True))
    for field in ("reserve_primary_percent", "reserve_secondary_percent"):
        if field not in current:
            op.add_column("accounts", sa.Column(field, sa.Integer(), nullable=False, server_default=sa.text("0")))


def downgrade() -> None:
    current = _account_columns()
    for field in ("reserve_secondary_percent", "reserve_primary_percent", "subscription_expires_on"):
        if field in current:
            op.drop_column("accounts", field)
