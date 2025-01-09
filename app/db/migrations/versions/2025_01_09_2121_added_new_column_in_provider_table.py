"""added new column "max_cc_payment_amount" in provider table

Revision ID: e339e3730b47
Revises: 0af6b748271b
Create Date: 2025-01-09 21:21:09.904045

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = 'e339e3730b47'
down_revision: Union[str, None] = '0af6b748271b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    """
    Add the `max_cc_payment_amount` column to the `providers` table.
    """
    op.add_column(
        'providers',
        sa.Column('max_cc_payment_amount', sa.Integer, nullable=True)
    )


def downgrade():
    """
    Remove the `max_cc_payment_amount` column from the `providers` table.
    """
    op.drop_column('providers', 'max_cc_payment_amount')