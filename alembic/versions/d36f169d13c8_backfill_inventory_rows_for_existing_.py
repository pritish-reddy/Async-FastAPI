"""backfill inventory rows for existing products

Revision ID: d36f169d13c8
Revises: 2e2edda050f8
Create Date: 2026-12-11 02:11:25.356811

"""

from typing import Sequence, Union

import sqlalchemy as sa

from alembic import op

# revision identifiers, used by Alembic.
revision: str = "d36f169d13c8"
down_revision: Union[str, Sequence[str], None] = "2e2edda050f8"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute(
        """
        INSERT INTO inventory (product_id, available_quantity)
        SELECT id, 0
        FROM products
        WHERE id NOT IN (SELECT product_id FROM inventory)
        ON CONFLICT (product_id) DO NOTHING;
        """
    )


def downgrade() -> None:
    """Downgrade schema."""
    pass
