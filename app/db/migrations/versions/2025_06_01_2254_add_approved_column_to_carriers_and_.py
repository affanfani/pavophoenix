"""add_approved_column_to_carriers_and_intermediaries

Revision ID: 75bf5e9930a9
Revises: 6aa40262cd92
Create Date: 2025-06-01 22:54:12.096321

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '75bf5e9930a9'
down_revision: Union[str, None] = '6aa40262cd92'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


from sqlalchemy.dialects import mysql

def upgrade() -> None:
    # Add 'approved' column to carriers table
    op.add_column('carriers', sa.Column('approved', mysql.TINYINT(1), nullable=False, server_default=sa.text('0')))
    
    # Add 'approved' column to intermediaries table
    op.add_column('intermediaries', sa.Column('approved', mysql.TINYINT(1), nullable=False, server_default=sa.text('0')))

    # Set existing rows to have 'approved' as 0 (false)
    op.execute("UPDATE carriers SET approved = 0 WHERE approved IS NULL")
    op.execute("UPDATE intermediaries SET approved = 0 WHERE approved IS NULL")


def downgrade() -> None:
    # Remove 'approved' column from carriers table
    op.drop_column('carriers', 'approved')
    
    # Remove 'approved' column from intermediaries table
    op.drop_column('intermediaries', 'approved')
