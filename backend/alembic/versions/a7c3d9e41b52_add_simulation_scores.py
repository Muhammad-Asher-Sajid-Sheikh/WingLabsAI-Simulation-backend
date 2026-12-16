"""add simulation_scores

Revision ID: a7c3d9e41b52
Revises: 1f2c5392eb12
Create Date: 2026-12-15 18:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'a7c3d9e41b52'
down_revision = '1f2c5392eb12'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table('simulation_scores',
    sa.Column('id', sa.Integer(), nullable=False),
    sa.Column('user_id', sa.Integer(), nullable=False),
    sa.Column('player_name', sa.String(length=120), nullable=False),
    sa.Column('player_email', sa.String(length=255), nullable=True),
    sa.Column('score', sa.Float(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_index(op.f('ix_simulation_scores_user_id'), 'simulation_scores', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_simulation_scores_user_id'), table_name='simulation_scores')
    op.drop_table('simulation_scores')