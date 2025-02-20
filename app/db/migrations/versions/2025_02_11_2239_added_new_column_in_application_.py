"""Added new column in application_payments table.

Revision ID: 437525cf9240
Revises: e339e3730b47
Create Date: 2025-02-11 22:39:11.479337

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '437525cf9240'
down_revision: Union[str, None] = '4dfef81dd055'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column('application_payments', sa.Column('paid_by', sa.String(length=128), nullable=True))

def downgrade():
    op.drop_column('application_payments', 'paid_by')
