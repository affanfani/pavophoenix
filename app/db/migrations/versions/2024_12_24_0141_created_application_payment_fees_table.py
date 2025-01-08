"""created application_payment_fees table

Revision ID: 4ee397c2b149
Revises: 0af6b748271b
Create Date: 2025-01-03 01:41:13.730140

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
# from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '4ee397c2b149'
down_revision: Union[str, None] = '9e07c61890fd'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():

    # Create the table application_payment_fees
    op.create_table(
        'application_payment_fees',
        sa.Column('id', sa.Integer, primary_key=True, nullable=False, autoincrement=True),
        sa.Column('application_id', sa.Integer, sa.ForeignKey('applications.id', name='fk_pay_applications_id'), nullable=False, index=True),
        sa.Column('fee_type', sa.Enum('late', 'cancel', name='apply_fee_type_enum'), nullable=False), 
        sa.Column('amount', sa.DECIMAL(10, 2), nullable=False),
        sa.Column('next_due_date', sa.DateTime, nullable=False),
        sa.Column('paid', sa.Boolean, nullable=False, server_default=sa.text('FALSE')),
        sa.Column('created_at', sa.DateTime, server_default=sa.text('CURRENT_TIMESTAMP'), nullable=False),
        sa.Column('updated_at', sa.DateTime, nullable=True),
        sa.Column('deleted_at', sa.DateTime, nullable=True),
    )


def downgrade():
    # Drop the table application_payment_fees
    op.drop_table('application_payment_fees')