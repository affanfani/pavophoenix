"""Added new column 'created_by' & updated_by for admin payments.

Revision ID: c15351054e46
Revises: d4f91c812b33
Create Date: 2025-04-24 21:30:25.569919

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = 'c15351054e46'
down_revision: Union[str, None] = '0125f81a373f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column('application_payments', sa.Column('created_by', sa.Integer(), nullable=True))
    op.add_column('application_payments', sa.Column('updated_by', sa.Integer(), nullable=True))


def downgrade():
    op.drop_column('application_payments', 'updated_by')
    op.drop_column('application_payments', 'created_by')