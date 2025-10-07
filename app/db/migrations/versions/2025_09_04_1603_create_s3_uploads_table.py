"""create s3_uploads table

Revision ID: c3f52db314c0
Revises: add_completion_fields
Create Date: 2025-09-04 16:03:31.193328

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = 'c3f52db314c0'
down_revision: Union[str, None] = 'add_completion_fields'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Create s3_uploads table for tracking S3 file uploads
    # Check if table exists first (it may have been created manually)
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if 's3_uploads' in inspector.get_table_names():
        print("Table 's3_uploads' already exists, skipping creation")
        return
    
    op.create_table(
        's3_uploads',
        sa.Column('id', sa.Integer(), nullable=False, autoincrement=True),
        sa.Column('filename', sa.String(length=255), nullable=False),
        sa.Column('s3_path', sa.String(length=500), nullable=False),
        sa.Column('file_type', sa.String(length=50), nullable=True),
        sa.Column('application_id', sa.String(length=50), nullable=True),
        sa.Column('quote_id', sa.String(length=50), nullable=True),
        sa.Column('entity_type', sa.String(length=50), nullable=True),
        sa.Column('entity_id', sa.String(length=50), nullable=True),
        sa.Column('uploaded_at', sa.DateTime(), server_default=sa.func.current_timestamp(), nullable=True),
        sa.Column('uploaded_by', sa.String(length=255), nullable=True),
        sa.Column('meta_data', mysql.JSON(), nullable=True),  # Using meta_data instead of metadata
        sa.PrimaryKeyConstraint('id'),
        mysql_engine='InnoDB',
        mysql_charset='utf8mb4',
        mysql_collate='utf8mb4_unicode_ci',
        comment='Tracks all files uploaded to S3 with their organized paths'
    )
    
    # Create indexes for common queries
    op.create_index('idx_filename', 's3_uploads', ['filename'])
    op.create_index('idx_s3_path', 's3_uploads', ['s3_path'])
    op.create_index('idx_application_id', 's3_uploads', ['application_id'])
    op.create_index('idx_quote_id', 's3_uploads', ['quote_id'])
    op.create_index('idx_uploaded_at', 's3_uploads', ['uploaded_at'])


def downgrade() -> None:
    # Check if table exists before trying to drop it
    conn = op.get_bind()
    inspector = sa.inspect(conn)
    if 's3_uploads' not in inspector.get_table_names():
        print("Table 's3_uploads' does not exist, skipping drop")
        return
        
    # Drop indexes
    op.drop_index('idx_uploaded_at', table_name='s3_uploads')
    op.drop_index('idx_quote_id', table_name='s3_uploads')
    op.drop_index('idx_application_id', table_name='s3_uploads')
    op.drop_index('idx_s3_path', table_name='s3_uploads')
    op.drop_index('idx_filename', table_name='s3_uploads')
    
    # Drop table
    op.drop_table('s3_uploads')
