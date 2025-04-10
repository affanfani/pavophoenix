"""Added new Column next_status_date.

Revision ID: ad50a0c5e01a
Revises: e339e3730b47
Create Date: 2025-02-21 00:20:49.212465

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
# from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = 'ad50a0c5e01a'
down_revision: Union[str, None] = 'e339e3730b47'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Add the next_status_date column to the application_statuses table
    op.add_column('application_statuses', sa.Column('next_status_date', sa.DateTime(), nullable=True))


def downgrade():
    # Remove the next_status_date column from the application_statuses table
    op.drop_column('application_statuses', 'next_status_date')