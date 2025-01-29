"""Added new Table unsubscribe_tokens

Revision ID: 4dfef81dd055
Revises: 0af6b748271b
Create Date: 2025-01-09 21:39:33.447092

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '4dfef81dd055'
down_revision: Union[str, None] = '0af6b748271b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    op.create_table(
        'unsubscribe_tokens',
        sa.Column('id', sa.Integer(), autoincrement=True, nullable=False),
        sa.Column('email', sa.String(length=128), nullable=True),
        sa.Column('token', sa.String(length=64), nullable=False),
        sa.Column('is_used', sa.Boolean(), nullable=True, default=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column('deleted_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('token'),
        sa.Index('ix_unsubscribe_tokens_token', 'token')
    )

def downgrade():
    op.drop_table('unsubscribe_tokens')
