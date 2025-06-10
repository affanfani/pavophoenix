"""merge heads

Revision ID: 6aa40262cd92
Revises: f4ee5222e409, 8c97700d7fca
Create Date: 2025-06-01 21:34:36.691060

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6aa40262cd92'
down_revision: Union[str, None] = ('f4ee5222e409', '8c97700d7fca')
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
