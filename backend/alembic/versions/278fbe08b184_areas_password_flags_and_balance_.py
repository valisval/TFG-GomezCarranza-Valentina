"""areas, password flags and balance adjustment

Revision ID: 278fbe08b184
Revises: a3c91d7e5b20
Create Date: 2026-11-09 11:39:14.629213

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '278fbe08b184'
down_revision: Union[str, None] = 'a3c91d7e5b20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # --- Areas: tabla nueva y conversion de employees.area (texto) a employees.area_id (FK) ---
    op.create_table('areas',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('name', sa.String(length=100), nullable=False),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('name')
    )
    op.create_index('uq_area_name_lower', 'areas', [sa.text('lower(name)')], unique=True)

    op.add_column('employees', sa.Column('area_id', sa.Integer(), nullable=True))
    op.create_foreign_key('fk_employees_area_id', 'employees', 'areas', ['area_id'], ['id'])

    # Cada valor distinto (sin espacios sobrantes y sin distinguir mayusculas) pasa a ser un area;
    # se conserva la primera grafia encontrada. Un valor vacio queda en "Sin área".
    bind = op.get_bind()
    area_ids = {}
    for employee_id, raw_area in bind.execute(sa.text('SELECT id, area FROM employees ORDER BY id')).fetchall():
        name = (raw_area or '').strip() or 'Sin área'
        key = name.lower()
        if key not in area_ids:
            bind.execute(sa.text('INSERT INTO areas (name) VALUES (:name)'), {'name': name})
            area_ids[key] = bind.execute(sa.text('SELECT id FROM areas WHERE name = :name'), {'name': name}).scalar()
        bind.execute(
            sa.text('UPDATE employees SET area_id = :area_id WHERE id = :employee_id'),
            {'area_id': area_ids[key], 'employee_id': employee_id},
        )

    op.alter_column('employees', 'area_id', existing_type=sa.Integer(), nullable=False)
    op.drop_column('employees', 'area')

    # --- Saldos ajustados a mano ---
    op.add_column('leave_balances', sa.Column('manually_adjusted', sa.Boolean(), server_default='false', nullable=False))

    # --- Seguridad de usuarios ---
    op.add_column('users', sa.Column('must_change_password', sa.Boolean(), server_default='false', nullable=False))
    op.add_column('users', sa.Column('token_version', sa.Integer(), server_default='0', nullable=False))


def downgrade() -> None:
    op.drop_column('users', 'token_version')
    op.drop_column('users', 'must_change_password')
    op.drop_column('leave_balances', 'manually_adjusted')

    op.add_column('employees', sa.Column('area', sa.String(length=100), nullable=True))
    op.execute('UPDATE employees SET area = (SELECT name FROM areas WHERE areas.id = employees.area_id)')
    op.alter_column('employees', 'area', existing_type=sa.String(length=100), nullable=False)
    op.drop_constraint('fk_employees_area_id', 'employees', type_='foreignkey')
    op.drop_column('employees', 'area_id')
    op.drop_index('uq_area_name_lower', table_name='areas')
    op.drop_table('areas')
