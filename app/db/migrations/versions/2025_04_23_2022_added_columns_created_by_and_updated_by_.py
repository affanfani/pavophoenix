"""Added columns 'created_by' and 'updated_by' for admin payments.

Revision ID: 94813137baa0
Revises: d4f91c812b33
Create Date: 2025-04-23 20:22:24.542328

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '94813137baa0'
down_revision: Union[str, None] = 'd4f91c812b33'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None



def upgrade():
    op.add_column('application_payments', sa.Column('created_by', sa.Integer(), nullable=True))
    op.add_column('application_payments', sa.Column('update_by', sa.Integer(), nullable=True))


def downgrade():
    op.drop_column('application_payments', 'update_by')
    op.drop_column('application_payments', 'created_by')