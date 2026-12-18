"""merge puzzle and certificate migrations

Revision ID: 3232feb71453
Revises: d3a85b1c7e92, b41d7e9a2c10
Create Date: 2026-12-18 12:06:43.192796
"""
from alembic import op
import sqlalchemy as sa


revision = '3232feb71453'
down_revision = ('d3a85b1c7e92', 'b41d7e9a2c10')
branch_labels = None
depends_on = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
