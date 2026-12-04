"""Drop the example items table."""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Remove the example table that releases 1.0.0 to 1.0.3 created."""
    op.drop_index("ix_item_name", table_name="item")
    op.drop_table("item")


def downgrade() -> None:
    """Restore the example table."""
    op.create_table(
        "item",
        sa.Column("id", sa.Integer(), primary_key=True, nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
    )
    op.create_index("ix_item_name", "item", ["name"])
