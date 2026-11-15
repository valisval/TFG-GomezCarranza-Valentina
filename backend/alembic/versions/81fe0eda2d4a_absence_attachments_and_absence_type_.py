"""absence attachments and absence type flags

Revision ID: 81fe0eda2d4a
Revises: b2df0914df4f
Create Date: 2026-11-09 18:36:48.104218

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '81fe0eda2d4a'
down_revision: Union[str, None] = 'b2df0914df4f'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('absence_attachments',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('absence_id', sa.Integer(), nullable=False),
    sa.Column('original_filename', sa.String(length=150), nullable=False),
    sa.Column('stored_name', sa.String(length=64), nullable=False),
    sa.Column('content_type', sa.String(length=50), nullable=False),
    sa.Column('size_bytes', sa.Integer(), nullable=False),
    sa.Column('sha256', sa.String(length=64), nullable=False),
    sa.Column('uploaded_by_id', sa.Integer(), nullable=False),
    sa.Column('uploaded_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['absence_id'], ['absences.id'], ondelete='CASCADE'),
    sa.ForeignKeyConstraint(['uploaded_by_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('stored_name')
    )
    op.create_index(op.f('ix_absence_attachments_absence_id'), 'absence_attachments', ['absence_id'], unique=False)
    op.add_column('absence_types', sa.Column('is_sensitive', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('absence_types', sa.Column('counts_for_absenteeism', sa.Boolean(), server_default='true', nullable=False))

    # Valores iniciales para los tipos que ya existen, de modo que el motivo de salud quede reservado y las ausencias
    # planificadas no entren en el indice desde el primer momento. Despues los gobierna LEAVE_RULES (app/seed.py).
    op.execute("UPDATE absence_types SET is_sensitive = true WHERE code IN ('enfermedad', 'art')")
    op.execute("UPDATE absence_types SET counts_for_absenteeism = false WHERE code IN ('vacaciones', 'cumpleanos')")


def downgrade() -> None:
    op.drop_column('absence_types', 'counts_for_absenteeism')
    op.drop_column('absence_types', 'is_sensitive')
    op.drop_index(op.f('ix_absence_attachments_absence_id'), table_name='absence_attachments')
    op.drop_table('absence_attachments')
