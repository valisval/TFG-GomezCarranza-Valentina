"""absence late registration note

Revision ID: d4e8a1c7b905
Revises: 81fe0eda2d4a
Create Date: 2026-11-15 14:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4e8a1c7b905'
down_revision: Union[str, None] = '81fe0eda2d4a'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Nota que deja HR Manager al registrar una ausencia con fecha pasada (obligatoria en ese caso). Nullable: las
    # ausencias existentes y todas las cargadas en termino quedan sin nota.
    op.add_column('absences', sa.Column('late_registration_note', sa.String(length=500), nullable=True))


def downgrade() -> None:
    op.drop_column('absences', 'late_registration_note')
