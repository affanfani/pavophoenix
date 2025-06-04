"""Added updated_at and updated_at in application disbursement table

Revision ID: 06a9a6b74d5a
Revises: 75bf5e9930a9
Create Date: 2025-06-04 22:48:51.239897

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision: str = '06a9a6b74d5a'
down_revision: Union[str, None] = '75bf5e9930a9'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column(
        'application_disbursements',
        sa.Column('updated_by', sa.Integer(), nullable=True)
    )
    op.add_column(
        'application_disbursements',
        sa.Column('updated_at', sa.DateTime(), nullable=True)
    )

def downgrade():
    op.drop_column('application_disbursements', 'updated_by')
    op.drop_column('application_disbursements', 'updated_at')