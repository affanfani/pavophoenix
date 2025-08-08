"""Add line_of_business_uid column to endorsement table

Revision ID: 151f4d134e15
Revises: 75bf5e9930a9
Create Date: 2025-07-28 21:35:27.816552
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '151f4d134e15'
down_revision: Union[str, None] = '06a9a6b74d5a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # 1. Add the column
    op.add_column('endorsements',
        sa.Column('line_of_business_uid', sa.String(length=35), nullable=True)
    )

    # 2. Add the foreign key constraint
    op.create_foreign_key(
        constraint_name='fk_endorsements_line_of_business_uid',
        source_table='endorsements',
        referent_table='lines_of_business',
        local_cols=['line_of_business_uid'],
        remote_cols=['line_of_business_uid'],
        ondelete='SET NULL'
    )


def downgrade():
    op.drop_constraint('fk_endorsements_line_of_business_uid', 'endorsements', type_='foreignkey')
    op.drop_column('endorsements', 'line_of_business_uid')
