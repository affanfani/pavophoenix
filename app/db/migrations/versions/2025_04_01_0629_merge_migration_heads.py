"""merge_migration_heads

Revision ID: d4917dc914a2
Revises: d58a7c3cd7b6, 1961ee847307
Create Date: 2025-04-01 06:29:24.350769

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4917dc914a2'
down_revision: Union[str, None] = ('d58a7c3cd7b6', '1961ee847307')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
