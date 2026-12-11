"""Enable pg_trgm and index active catalog searches and price ordering."""

from sqlalchemy import text

from alembic import op

revision = "b962ed0f4a31"
down_revision = "ab12ef479d63"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("CREATE EXTENSION IF NOT EXISTS pg_trgm")
    active = text("is_active IS TRUE")
    op.create_index(
        "ix_products_active_name_trgm",
        "products",
        ["name"],
        postgresql_using="gin",
        postgresql_ops={"name": "gin_trgm_ops"},
        postgresql_where=active,
    )
    op.create_index(
        "ix_products_active_price_id",
        "products",
        ["price", "id"],
        postgresql_where=active,
    )


def downgrade() -> None:
    op.drop_index("ix_products_active_price_id", table_name="products")
    op.drop_index("ix_products_active_name_trgm", table_name="products")
    # pg_trgm is database-wide and may have been installed for other objects.
