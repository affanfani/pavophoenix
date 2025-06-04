"""Add policy_uid and endorsement_uid to application_disbursements

Revision ID: 8c97700d7fca
Revises: 5cd79da26cb2
Create Date: 2025-05-26 23:25:18.698086

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '8c97700d7fca'
down_revision: Union[str, None] = '5cd79da26cb2'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.add_column('application_disbursements', sa.Column('policy_uid', sa.String(length=255), nullable=False))
    op.add_column('application_disbursements', sa.Column('endorsement_uid', sa.String(length=255), nullable=True))

def downgrade():
    op.drop_column('application_disbursements', 'endorsement_uid')
    op.drop_column('application_disbursements', 'policy_uid')
