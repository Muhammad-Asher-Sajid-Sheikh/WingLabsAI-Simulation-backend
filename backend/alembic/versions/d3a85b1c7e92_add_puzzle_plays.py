"""add puzzle plays

Revision ID: d3a85b1c7e92
Revises: c9d2a7e5f318
Create Date: 2026-12-18 10:00:00.000000
"""
from alembic import op
import sqlalchemy as sa


revision = 'd3a85b1c7e92'
down_revision = 'c9d2a7e5f318'
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        'puzzle_plays',
        sa.Column('id', sa.Integer(), nullable=False),
        sa.Column('user_id', sa.Integer(), nullable=False),
        sa.Column('puzzle_date', sa.Date(), nullable=False),
        sa.Column('answer', sa.String(length=20), nullable=False),
        sa.Column('guesses', sa.JSON(), nullable=False),
        sa.Column('status', sa.String(length=10), nullable=False),
        sa.Column('points_awarded', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('finished_at', sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(['user_id'], ['users.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', 'puzzle_date', name='uq_puzzle_user_date'),
    )
    op.create_index(op.f('ix_puzzle_plays_user_id'), 'puzzle_plays', ['user_id'], unique=False)


def downgrade() -> None:
    op.drop_index(op.f('ix_puzzle_plays_user_id'), table_name='puzzle_plays')
    op.drop_table('puzzle_plays')
