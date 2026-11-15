"""add holidays

Revision ID: a3c91d7e5b20
Revises: 58688f8e7e59
Create Date: 2026-11-01 12:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'a3c91d7e5b20'
down_revision: Union[str, None] = '58688f8e7e59'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('holidays',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('date', sa.Date(), nullable=False),
    sa.Column('name', sa.String(length=150), nullable=False),
    sa.Column('kind', sa.String(length=20), nullable=False),
    sa.Column('jurisdiction', sa.String(length=10), nullable=True),
    sa.Column('excludes_business_days', sa.Boolean(), nullable=False),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_holidays_date'), 'holidays', ['date'], unique=False)
    # Unico por fecha y jurisdiccion; COALESCE para que los nacionales (NULL) tampoco se dupliquen.
    op.create_index('uq_holiday_date_jurisdiction', 'holidays', ['date', sa.text("coalesce(jurisdiction, '')")], unique=True)


def downgrade() -> None:
    op.drop_index('uq_holiday_date_jurisdiction', table_name='holidays')
    op.drop_index(op.f('ix_holidays_date'), table_name='holidays')
    op.drop_table('holidays')
