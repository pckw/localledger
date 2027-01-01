"""Bank-Kategorien entfernen

Revision ID: 5c2d9e41a7b3
Revises: 1b14eb118282
Create Date: 2026-12-20 15:30:00

Bank categories are no longer used at all. Transactions categorized from a
bank category become uncategorized; categories kept from a deleted rule
(source ``rule`` without rule) get the new source ``kept``.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "5c2d9e41a7b3"
down_revision: str | Sequence[str] | None = "1b14eb118282"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD_SOURCES = ("manual", "rule", "bank", "none")
NEW_SOURCES = ("manual", "rule", "kept", "none")


def _source_type(values: Sequence[str]) -> sa.Enum:
    return sa.Enum(
        *values,
        name="category_source",
        native_enum=False,
        create_constraint=True,
        length=32,
    )


def upgrade() -> None:
    op.execute(
        "UPDATE \"transaction\" SET category_id = NULL, category_source = 'none' "
        "WHERE category_source = 'bank'"
    )
    with op.batch_alter_table("transaction", schema=None) as batch_op:
        batch_op.drop_constraint("category_source", type_="check")
        batch_op.drop_column("bank_category")
        batch_op.alter_column(
            "category_source",
            existing_type=sa.String(length=32),
            type_=_source_type(NEW_SOURCES),
            existing_nullable=False,
        )
    op.execute(
        "UPDATE \"transaction\" SET category_source = 'kept' "
        "WHERE category_source = 'rule' AND rule_id IS NULL"
    )
    op.drop_table("bank_category_mapping")
    with op.batch_alter_table("account", schema=None) as batch_op:
        batch_op.drop_column("use_bank_categories")


def downgrade() -> None:
    with op.batch_alter_table("account", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "use_bank_categories", sa.Boolean(), server_default=sa.text("1"), nullable=False
            )
        )
    op.create_table(
        "bank_category_mapping",
        sa.Column("id", sa.Integer(), nullable=False),
        sa.Column("account_id", sa.Integer(), nullable=False),
        sa.Column("bank_category", sa.String(length=200), nullable=False),
        sa.Column("category_id", sa.Integer(), nullable=True),
        sa.ForeignKeyConstraint(
            ["account_id"], ["account.id"], name=op.f("fk_bank_category_mapping_account_id_account")
        ),
        sa.ForeignKeyConstraint(
            ["category_id"],
            ["category.id"],
            name=op.f("fk_bank_category_mapping_category_id_category"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_bank_category_mapping")),
        sa.UniqueConstraint(
            "account_id",
            "bank_category",
            name=op.f("uq_bank_category_mapping_account_id_bank_category"),
        ),
    )
    op.execute("UPDATE \"transaction\" SET category_source = 'rule' WHERE category_source = 'kept'")
    with op.batch_alter_table("transaction", schema=None) as batch_op:
        batch_op.drop_constraint("category_source", type_="check")
        batch_op.add_column(sa.Column("bank_category", sa.String(length=200), nullable=True))
        batch_op.alter_column(
            "category_source",
            existing_type=sa.String(length=32),
            type_=_source_type(OLD_SOURCES),
            existing_nullable=False,
        )
