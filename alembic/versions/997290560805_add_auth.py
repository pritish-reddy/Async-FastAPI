"""add auth

Revision ID: 997290560805
Revises: 0fa1c53bd428
Create Date: 2026-12-12 09:34:38.484283

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '997290560805'
down_revision: Union[str, Sequence[str], None] = '0fa1c53bd428'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
