"""Index order creation time for selective sales reporting windows."""

from alembic import op

revision = "37d8ef30b5a7"
down_revision = "b962ed0f4a31"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index("ix_orders_created_at", "orders", ["created_at"])


def downgrade() -> None:
    op.drop_index("ix_orders_created_at", table_name="orders")
