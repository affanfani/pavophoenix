"""Added Payment_status and Payment_status_date in application_payment table

Revision ID: d58a7c3cd7b6
Revises: bec50b63d205
Create Date: 2025-01-24 22:52:22.718649

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = 'd58a7c3cd7b6'
down_revision: Union[str, None] = 'bec50b63d205'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Add 'payment_status_date' column if it doesn't exist
    op.add_column(
        'application_payments',
        sa.Column('payment_status_date', sa.DateTime(), nullable=True)
    )

def downgrade():
    # Remove 'payment_status_date' column
    op.drop_column('application_payments', 'payment_status_date')