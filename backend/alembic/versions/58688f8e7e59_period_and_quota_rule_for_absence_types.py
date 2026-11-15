"""period and quota rule for absence types

Revision ID: 58688f8e7e59
Revises: 6f162dc4e3ff
Create Date: 2026-10-25 18:29:21.655492

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '58688f8e7e59'
down_revision: Union[str, None] = '6f162dc4e3ff'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


# Renombre de codigos de tipo de ausencia (los saldos y ausencias referencian por id, no se ven afectados).
CODE_RENAMES = {
    'fallecimiento_1': 'fallecimiento_hermano',
    'fallecimiento_2': 'fallecimiento_familiar_directo',
}


def upgrade() -> None:
    op.add_column('absence_types', sa.Column('period_start_month', sa.Integer(), server_default='1', nullable=False))
    op.add_column('absence_types', sa.Column('period_start_day', sa.Integer(), server_default='1', nullable=False))
    op.add_column('absence_types', sa.Column('quota_rule', sa.JSON(), nullable=True))

    for old, new in CODE_RENAMES.items():
        op.execute(sa.text('UPDATE absence_types SET code = :new WHERE code = :old').bindparams(old=old, new=new))


def downgrade() -> None:
    for old, new in CODE_RENAMES.items():
        op.execute(sa.text('UPDATE absence_types SET code = :old WHERE code = :new').bindparams(old=old, new=new))

    op.drop_column('absence_types', 'quota_rule')
    op.drop_column('absence_types', 'period_start_day')
    op.drop_column('absence_types', 'period_start_month')
