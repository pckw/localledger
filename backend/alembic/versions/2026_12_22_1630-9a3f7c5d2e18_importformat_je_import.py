"""Importformat je Import merken

Revision ID: 9a3f7c5d2e18
Revises: 5c2d9e41a7b3
Create Date: 2026-12-22 16:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "9a3f7c5d2e18"
down_revision: str | None = "5c2d9e41a7b3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("import_batch") as batch_op:
        # All earlier imports came from the bank export.
        batch_op.add_column(
            sa.Column(
                "format_id",
                sa.String(length=64),
                nullable=False,
                server_default="bank_umsatzuebersicht_v1",
            )
        )
    with op.batch_alter_table("import_batch") as batch_op:
        batch_op.alter_column("format_id", server_default=None)


def downgrade() -> None:
    with op.batch_alter_table("import_batch") as batch_op:
        batch_op.drop_column("format_id")
