"""add simulation scenario results

Revision ID: f6a1c2d3e4b5
Revises: e7c4a2f9d531
Create Date: 2026-12-18 19:04:12
"""
from alembic import op
import sqlalchemy as sa


revision = "f6a1c2d3e4b5"
down_revision = "e7c4a2f9d531"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "simulation_scenario_results",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("scenario_id", sa.Integer(), nullable=False),
        sa.Column("score", sa.Float(), nullable=False),
        sa.Column("notes", sa.Text(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], ondelete="CASCADE"),
        sa.PrimaryKeyConstraint("id"),
    )
    op.create_index(
        op.f("ix_simulation_scenario_results_user_id"),
        "simulation_scenario_results",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    op.drop_index(
        op.f("ix_simulation_scenario_results_user_id"),
        table_name="simulation_scenario_results",
    )
    op.drop_table("simulation_scenario_results")
