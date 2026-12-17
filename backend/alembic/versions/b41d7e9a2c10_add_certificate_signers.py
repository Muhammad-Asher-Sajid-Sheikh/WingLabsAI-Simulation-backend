"""add signers to certificates

Revision ID: b41d7e9a2c10
Revises: c9d2a7e5f318
"""
import json
from pathlib import Path

import sqlalchemy as sa
from alembic import op

revision = "b41d7e9a2c10"
down_revision = "c9d2a7e5f318"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("certificates", sa.Column("signers", sa.JSON(), nullable=True))
    # give already-issued certificates today's signers, so later edits don't change them
    path = Path(__file__).resolve().parents[2] / "assets" / "certificates" / "signers.json"
    signers = json.loads(path.read_text(encoding="utf-8"))
    table = sa.table("certificates", sa.column("signers", sa.JSON()))
    op.execute(table.update().values(signers=signers))


def downgrade() -> None:
    op.drop_column("certificates", "signers")