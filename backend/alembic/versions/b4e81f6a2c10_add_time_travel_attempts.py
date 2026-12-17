"""add time travel attempts

Revision ID: b4e81f6a2c10
Revises: 22f82982296c
Create Date: 2026-12-17 12:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'b4e81f6a2c10'
down_revision = '22f82982296c'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'time_travel_attempts',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('scenario_id', sa.String(length=60), nullable=False),
        sa.Column('answer', sa.Text(), nullable=False),
        sa.Column('input_mode', sa.String(length=10), nullable=False),
        sa.Column('score', sa.Integer(), nullable=False),
        sa.Column('accident_prevented', sa.Boolean(), nullable=False),
        sa.Column('evaluation', sa.JSON(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_time_travel_attempts_user_id'), 'time_travel_attempts', ['user_id'], unique=False)
    op.create_index(op.f('ix_time_travel_attempts_scenario_id'), 'time_travel_attempts', ['scenario_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_time_travel_attempts_scenario_id'), table_name='time_travel_attempts')
    op.drop_index(op.f('ix_time_travel_attempts_user_id'), table_name='time_travel_attempts')
    op.drop_table('time_travel_attempts')
