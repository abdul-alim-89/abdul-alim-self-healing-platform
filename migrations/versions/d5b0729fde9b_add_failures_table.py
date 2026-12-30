"""add failures table

Revision ID: d5b0729fde9b
Revises: ab8eedc9da0b
Create Date: 2026-12-29 17:47:37.705388

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd5b0729fde9b'
down_revision: Union[str, Sequence[str], None] = 'ab8eedc9da0b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
