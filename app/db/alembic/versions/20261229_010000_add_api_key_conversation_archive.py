"""Add opt-in conversation recording to API keys."""

import sqlalchemy as sa
from alembic import op

revision = "20261229_010000_add_api_key_conversation_archive"
down_revision = "20261227_000000_add_conversation_archive_retention"
branch_labels = None
depends_on = None

_COLUMN = "conversation_archive_enabled"


def _columns() -> set[str]:
    inspector = sa.inspect(op.get_bind())
    return {column["name"] for column in inspector.get_columns("api_keys")}


def upgrade() -> None:
    if _COLUMN not in _columns():
        op.add_column("api_keys", sa.Column(_COLUMN, sa.Boolean(), server_default=sa.false(), nullable=False))


def downgrade() -> None:
    if _COLUMN in _columns():
        op.drop_column("api_keys", _COLUMN)
