"""added application_files table

Revision ID: 3303828d5770
Revises: 3647dde7aefb
Create Date: 2024-11-28 20:16:30.545147

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '3303828d5770'
down_revision: Union[str, None] = '0af6b748271b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'application_files',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('application_id', sa.Integer(), nullable=False),
        sa.Column('name', sa.String(length=200), nullable=False),
        sa.Column('type', sa.String(length=35), nullable=False),
        sa.Column('url', sa.String(length=2000), nullable=False),  # Added 'url' column
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=True),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.ForeignKeyConstraint(
            ['application_id'], ['applications.id'],
            name='fk_appfile_applications_id'
        ),
        sa.PrimaryKeyConstraint('id', name='pk_application_files')
    )
    op.create_index('ix_application_files_application_id', 'application_files', ['application_id'])
    op.add_column('applications', sa.Column('application_files', sa.Integer(), nullable=True))
    # ### end Alembic commands ###


def downgrade() -> None:
    # Drop the 'application_files' table
    op.drop_table('application_files')
    # Drop the relationship column from the 'applications' table
    op.drop_column('applications', 'application_files')
    # ### end Alembic commands ###
