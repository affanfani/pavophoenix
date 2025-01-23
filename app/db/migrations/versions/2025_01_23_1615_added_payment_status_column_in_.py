"""Added Payment_status column in application_payment.

Revision ID: 88292e6340e5
Revises: 0af6b748271b
Create Date: 2025-01-23 16:15:26.863086

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '88292e6340e5'
down_revision: Union[str, None] = '0af6b748271b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    """Add payment_status column to application_payments table."""
    op.add_column('application_payments', sa.Column('payment_status', sa.String(length=255), nullable=False))


def downgrade():
    """Remove payment_status column from application_payments table."""
    op.drop_column('application_payments', 'payment_status')