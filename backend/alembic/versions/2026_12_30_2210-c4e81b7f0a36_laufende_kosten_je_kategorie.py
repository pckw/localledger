"""Kategorien für laufende Kosten kennzeichnen

Revision ID: c4e81b7f0a36
Revises: 9a3f7c5d2e18
Create Date: 2026-12-30 22:10:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "c4e81b7f0a36"
down_revision: str | None = "9a3f7c5d2e18"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # In place, not in batch mode: recreating "category" would touch all tables
    # referencing it. Existing categories do not count until the user selects them.
    op.add_column(
        "category",
        sa.Column("running_cost", sa.Boolean(), nullable=False, server_default=sa.false()),
    )


def downgrade() -> None:
    op.drop_column("category", "running_cost")
