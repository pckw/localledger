"""Manueller Jahreswert für laufende Kosten je Kategorie

Revision ID: 3b96f1c8de54
Revises: e7a20d95b3c1
Create Date: 2026-12-30 22:45:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "3b96f1c8de54"
down_revision: str | None = "e7a20d95b3c1"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # In place, not in batch mode: recreating "category" would touch all tables
    # referencing it.
    op.add_column(
        "category", sa.Column("running_cost_manual_year_cents", sa.Integer(), nullable=True)
    )
    # Both values are always set together.
    op.execute(
        "UPDATE category SET running_cost_manual_year_cents = running_cost_manual_cents * 12"
    )


def downgrade() -> None:
    op.drop_column("category", "running_cost_manual_year_cents")
