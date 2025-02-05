"""Added effective_date column in application_statuses.

Revision ID: 5467c2328c4f
Revises: 4dfef81dd055
Create Date: 2025-01-11 01:18:56.515449

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '5467c2328c4f'
down_revision: Union[str, None] = '3303828d5770'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Add the status_effective_date column to the application_statuses table
    op.add_column('application_statuses', sa.Column('status_effective_date', sa.DateTime(), nullable=True))


def downgrade():
    # Remove the status_effective_date column from the application_statuses table
    op.drop_column('application_statuses', 'status_effective_date')