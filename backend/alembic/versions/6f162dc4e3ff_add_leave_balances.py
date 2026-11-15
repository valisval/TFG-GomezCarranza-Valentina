"""add leave balances

Revision ID: 6f162dc4e3ff
Revises: 74ba933a1054
Create Date: 2026-10-21 21:43:45.707425

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '6f162dc4e3ff'
down_revision: Union[str, None] = '74ba933a1054'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table('leave_balances',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('employee_id', sa.Integer(), nullable=False),
    sa.Column('absence_type_id', sa.Integer(), nullable=False),
    sa.Column('year', sa.Integer(), nullable=False),
    sa.Column('allocated_days', sa.Integer(), nullable=False),
    sa.ForeignKeyConstraint(['absence_type_id'], ['absence_types.id'], ),
    sa.ForeignKeyConstraint(['employee_id'], ['employees.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('employee_id', 'absence_type_id', 'year', name='uq_leave_balance')
    )
    op.add_column('absence_types', sa.Column('annual_days', sa.Integer(), nullable=True))
    op.add_column('absence_types', sa.Column('days_per_event', sa.Integer(), nullable=True))
    op.add_column('absence_types', sa.Column('counts_business_days', sa.Boolean(), server_default='true', nullable=False))
    op.add_column('users', sa.Column('employee_id', sa.Integer(), nullable=True))
    op.create_unique_constraint('uq_users_employee_id', 'users', ['employee_id'])
    op.create_foreign_key('fk_users_employee_id', 'users', 'employees', ['employee_id'], ['id'])


def downgrade() -> None:
    op.drop_constraint('fk_users_employee_id', 'users', type_='foreignkey')
    op.drop_constraint('uq_users_employee_id', 'users', type_='unique')
    op.drop_column('users', 'employee_id')
    op.drop_column('absence_types', 'counts_business_days')
    op.drop_column('absence_types', 'days_per_event')
    op.drop_column('absence_types', 'annual_days')
    op.drop_table('leave_balances')
