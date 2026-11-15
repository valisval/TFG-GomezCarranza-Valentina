"""password reset tokens and account activation

Revision ID: b2df0914df4f
Revises: 278fbe08b184
Create Date: 2026-11-09 13:05:18.932852

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2df0914df4f'
down_revision: Union[str, None] = '278fbe08b184'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('password_reset_tokens',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('purpose', sa.String(length=20), nullable=False),
    sa.Column('token_hash', sa.String(length=64), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('expires_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('used_at', sa.DateTime(timezone=True), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('token_hash')
    )
    op.create_index('ix_password_reset_tokens_user_purpose_created', 'password_reset_tokens', ['user_id', 'purpose', 'created_at'], unique=False)
    op.add_column('users', sa.Column('activated_at', sa.DateTime(timezone=True), nullable=True))

    # Cuentas existentes: las que ya tenian su contrasena propia quedan activadas desde su alta. Las que seguian
    # con una contrasena temporal sin cambiar (must_change_password = true) quedan "Activacion pendiente" y se
    # invalida esa contrasena (la conocia quien creo la cuenta): hay que reenviarles la invitacion.
    op.execute("UPDATE users SET activated_at = created_at WHERE must_change_password = false")
    op.execute("UPDATE users SET hashed_password = '!' WHERE must_change_password = true")

    op.drop_column('users', 'must_change_password')


def downgrade() -> None:
    op.add_column('users', sa.Column('must_change_password', sa.BOOLEAN(), server_default=sa.text('false'), autoincrement=False, nullable=False))
    # Las cuentas pendientes vuelven a "debe cambiar la contrasena" (la contrasena temporal original no se recupera)
    op.execute("UPDATE users SET must_change_password = true WHERE activated_at IS NULL")
    op.drop_column('users', 'activated_at')
    op.drop_index('ix_password_reset_tokens_user_purpose_created', table_name='password_reset_tokens')
    op.drop_table('password_reset_tokens')
