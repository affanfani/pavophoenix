"""Add completion fields to applications table

Revision ID: add_completion_fields
Revises: 06a9a6b74d5a
Create Date: 2025-08-04

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

revision: str = 'add_completion_fields'
down_revision: Union[str, None] = '06a9a6b74d5a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Add completed_at column
    op.add_column(
        'applications',
        sa.Column('completed_at', sa.DateTime(), nullable=True)
    )
    
    # Add completed_by column
    op.add_column(
        'applications',
        sa.Column('completed_by', sa.String(length=50), nullable=True)
    )
    
    # Add index on completed_at for performance
    op.create_index(
        'idx_applications_completed_at',
        'applications',
        ['completed_at']
    )


def downgrade():
    # Drop index
    op.drop_index('idx_applications_completed_at', table_name='applications')
    
    # Drop columns
    op.drop_column('applications', 'completed_by')
    op.drop_column('applications', 'completed_at')