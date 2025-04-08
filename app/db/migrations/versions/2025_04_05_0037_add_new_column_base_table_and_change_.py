"""Add new Column 'base table' and change the column name 'agency_uid' to 'record_uid' in provider_blacklist table.

Revision ID: 90acadfff006
Revises: bec50b63d205
Create Date: 2025-04-05 00:37:56.109824

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '90acadfff006'
down_revision: Union[str, None] = '1961ee847307'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade():
    # Add the new base_table column
    op.add_column('provider_blacklists', sa.Column('base_table', sa.String(length=50), nullable=True))

    # Rename the column 'agency_uid' to 'record_uid'
    op.alter_column('provider_blacklists', 'agency_uid', new_column_name='record_uid', type_=sa.String(length=35), existing_type=sa.String(length=35), nullable=False)
    op.drop_constraint('fk_probla_agencies_agency_uid', 'provider_blacklists', type_='foreignkey')


def downgrade():
    # Drop the base_table column
    op.drop_column('provider_blacklists', 'base_table')

    # Rename the column 'record_uid' back to 'agency_uid'
    op.alter_column('provider_blacklists', 'record_uid', new_column_name='agency_uid', type_=sa.String(length=35), existing_type=sa.String(length=35), nullable=False)
