"""created the application_disbursements table in the db and length for description in application_notes

Revision ID: 5cd79da26cb2
Revises: db7952083da7
Create Date: 2025-05-08 17:48:12.276353

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '5cd79da26cb2'
down_revision: Union[str, None] = 'db7952083da7'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.create_table(
        'application_disbursements',
        sa.Column('id', sa.Integer(), primary_key=True, autoincrement=True, nullable=False),
        sa.Column('application_id', sa.Integer(), sa.ForeignKey('applications.id'), nullable=False, index=True),
        sa.Column('amount', sa.Numeric(scale=2), nullable=False),
        sa.Column('payment_date', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('pay_to', sa.String(length=255), nullable=True),
        sa.Column('memo', sa.String(length=255), nullable=True),
        sa.Column('notes', sa.String(length=1024), nullable=True),
        sa.Column('created_by', sa.Integer(), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now()),
        sa.Column('deleted_by', sa.Integer(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
    )


def downgrade():
    op.drop_table('application_disbursements')
