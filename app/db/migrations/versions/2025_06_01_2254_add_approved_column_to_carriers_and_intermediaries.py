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
from alembic import op
import sqlalchemy as sa

def upgrade() -> None:
    # Use batch operations for safer column additions
    with op.batch_alter_table('carriers') as batch_op:
        batch_op.add_column(sa.Column('approved', mysql.TINYINT(display_width=1), nullable=False, server_default=sa.text('0')))

    with op.batch_alter_table('intermediaries') as batch_op:
        batch_op.add_column(sa.Column('approved', mysql.TINYINT(display_width=1), nullable=False, server_default=sa.text('0')))

    # Ensure all existing rows have 'approved' set to 0
    op.execute("UPDATE carriers SET approved = 0 WHERE approved IS NULL")
    op.execute("UPDATE intermediaries SET approved = 0 WHERE approved IS NULL")

def downgrade() -> None:
    # Use batch operations for safer column removals
    with op.batch_alter_table('carriers') as batch_op:
        batch_op.drop_column('approved')
    
    with op.batch_alter_table('intermediaries') as batch_op:
        batch_op.drop_column('approved')
