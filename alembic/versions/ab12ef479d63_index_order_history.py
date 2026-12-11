"""Index customer order history for descending keyset pagination."""

from sqlalchemy import text

from alembic import op

revision = "ab12ef479d63"
down_revision = "d36f169d13c8"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_orders_user_created_at_id",
        "orders",
        ["user_id", text("created_at DESC"), text("id DESC")],
    )


def downgrade() -> None:
    op.drop_index("ix_orders_user_created_at_id", table_name="orders")
