"""Manueller Monatswert für laufende Kosten je Kategorie

Revision ID: e7a20d95b3c1
Revises: c4e81b7f0a36
Create Date: 2026-12-30 22:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "e7a20d95b3c1"
down_revision: str | None = "c4e81b7f0a36"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # In place, not in batch mode: recreating "category" would touch all tables
    # referencing it.
    op.add_column("category", sa.Column("running_cost_manual_cents", sa.Integer(), nullable=True))


def downgrade() -> None:
    op.drop_column("category", "running_cost_manual_cents")
