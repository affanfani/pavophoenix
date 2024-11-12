"""Add 'submitted' to quotes_status_enum

Revision ID: e06bafd9a218
Revises: cb6b7ed6e40d
Create Date: 2024-11-12 18:54:26.783417

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'e06bafd9a218'
down_revision: Union[str, None] = 'cb6b7ed6e40d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.execute("""
        ALTER TABLE quotes MODIFY COLUMN status ENUM('created', 'selected', 'accepted', 'declined', 'error', 'submitted');
    """)

def downgrade() -> None:
    op.execute("""
        ALTER TABLE quotes MODIFY COLUMN status ENUM('created', 'selected', 'accepted', 'declined', 'error');
    """)
