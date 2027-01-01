"""Umsätze aufteilen

Revision ID: 8d15c2f7e9ab
Revises: 3b96f1c8de54
Create Date: 2026-12-31 15:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

# revision identifiers, used by Alembic.
revision: str = "8d15c2f7e9ab"
down_revision: str | None = "3b96f1c8de54"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Batch mode recreates the table: SQLite cannot add a named foreign key in place.
    # Foreign keys are off meanwhile and checked afterwards (db/migrate.py).
    with op.batch_alter_table("transaction") as batch_op:
        batch_op.add_column(sa.Column("split_parent_id", sa.Integer(), nullable=True))
        batch_op.create_foreign_key(
            batch_op.f("fk_transaction_split_parent_id_transaction"),
            "transaction",
            ["split_parent_id"],
            ["id"],
            ondelete="CASCADE",
        )
        batch_op.create_index(batch_op.f("ix_transaction_split_parent_id"), ["split_parent_id"])


def downgrade() -> None:
    # The originals are still there; without their parts they count again.
    op.execute(
        "UPDATE rule SET created_from_transaction_id = NULL WHERE created_from_transaction_id IN"
        ' (SELECT id FROM "transaction" WHERE split_parent_id IS NOT NULL)'
    )
    op.execute('DELETE FROM "transaction" WHERE split_parent_id IS NOT NULL')
    with op.batch_alter_table("transaction") as batch_op:
        batch_op.drop_index(batch_op.f("ix_transaction_split_parent_id"))
        batch_op.drop_constraint(
            batch_op.f("fk_transaction_split_parent_id_transaction"), type_="foreignkey"
        )
        batch_op.drop_column("split_parent_id")
