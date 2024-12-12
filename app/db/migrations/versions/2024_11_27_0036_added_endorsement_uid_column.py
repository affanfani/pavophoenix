"""added endorsement_uid column

Revision ID: 3647dde7aefb
Revises: fecfae92d57e
Create Date: 2024-11-27 00:36:15.949528

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import mysql

# revision identifiers, used by Alembic.
revision: str = '3647dde7aefb'
down_revision: Union[str, None] = 'fecfae92d57e'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Add `endorsement_uid` column to `application_payments` table
    op.add_column('application_payments', sa.Column('endorsement_uid', sa.String(length=35), nullable=True))
    op.create_foreign_key(
        'fk_apppay_endorsement_uid',
        'application_payments',
        'endorsements',
        ['endorsement_uid'],
        ['endorsement_uid']
    )

    # Add `endorsement_uid` column to `quotes` table
    op.add_column('quotes', sa.Column('endorsement_uid', sa.String(length=35), nullable=True))
    op.create_foreign_key(
        'fk_quo_endorsement_uid',
        'quotes',
        'endorsements',
        ['endorsement_uid'],
        ['endorsement_uid']
    )


def downgrade() -> None:
    # Remove foreign key and `endorsement_uid` column from `application_payments` table
    op.drop_constraint('fk_apppay_endorsement_uid', 'application_payments', type_='foreignkey')
    op.drop_column('application_payments', 'endorsement_uid')

    # Remove foreign key and `endorsement_uid` column from `quotes` table
    op.drop_constraint('fk_quo_endorsement_uid', 'quotes', type_='foreignkey')
    # ### end Alembic commands ###
