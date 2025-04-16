"""Add new column confirmation_date in application table.

Revision ID: d4f91c812b33
Revises: e8ca3df2393d
Create Date: 2025-04-11 17:15:38.834919

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = 'd4f91c812b33'
down_revision: Union[str, None] = 'e8ca3df2393d'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column('applications', sa.Column('confirmation_date', sa.DateTime(timezone=True), nullable=True))


def downgrade():
    op.drop_column('applications', 'confirmation_date')