"""Added Payment_status and Payment_status_date in application_payment table

Revision ID: 9dcf0fe58aaf
Revises: 0af6b748271b
Create Date: 2025-01-23 23:07:36.250221

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql
from sqlalchemy.engine.reflection import Inspector

# revision identifiers, used by Alembic.
revision: str = '9dcf0fe58aaf'
down_revision: Union[str, None] = '0af6b748271b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Create an inspector object to inspect the database
    conn = op.get_bind()
    inspector = Inspector.from_engine(conn)
    columns = inspector.get_columns('application_payments')

    # Check if 'payment_status' column already exists
    if not any(col['name'] == 'payment_status' for col in columns):
        op.add_column('application_payments', sa.Column('payment_status', sa.String(length=50), nullable=True))

    # Check if 'payment_status_date' column already exists
    if not any(col['name'] == 'payment_status_date' for col in columns):
        op.add_column('application_payments', sa.Column('payment_status_date', sa.DateTime(), nullable=True))

def downgrade():
    # Create an inspector object to inspect the database
    conn = op.get_bind()
    inspector = Inspector.from_engine(conn)
    columns = inspector.get_columns('application_payments')

    # Check if 'payment_status' column exists before dropping it
    if any(col['name'] == 'payment_status' for col in columns):
        op.drop_column('application_payments', 'payment_status')

    # Check if 'payment_status_date' column exists before dropping it
    if any(col['name'] == 'payment_status_date' for col in columns):
        op.drop_column('application_payments', 'payment_status_date')