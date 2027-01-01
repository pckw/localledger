"""SQLAlchemy ORM models (concept chapter 4).

Amounts are integer cents (ADR 0005), dates are stored as ISO dates.
"""

from datetime import date, datetime
from enum import StrEnum
from typing import Any

from sqlalchemy import (
    JSON,
    Boolean,
    Date,
    DateTime,
    Enum,
    ForeignKey,
    Index,
    Integer,
    MetaData,
    String,
    Text,
    UniqueConstraint,
    false,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

from localledger.domain.enums import CategoryKind, CategorySource, RuleField, RuleOperator

# Stable constraint names are required for Alembic batch migrations on SQLite.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


def _str_enum(enum_cls: type[StrEnum], name: str) -> Enum:
    """Store a StrEnum by value as VARCHAR with a CHECK constraint."""
    return Enum(
        enum_cls,
        name=name,
        native_enum=False,
        create_constraint=True,
        length=32,
        values_callable=lambda members: [member.value for member in members],
        validate_strings=True,
    )


class Base(DeclarativeBase):
    metadata = MetaData(naming_convention=NAMING_CONVENTION)


class Account(Base):
    __tablename__ = "account"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_number: Mapped[str] = mapped_column(String(64), unique=True)
    name: Mapped[str] = mapped_column(String(200))
    holder: Mapped[str | None] = mapped_column(String(200))
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    import_format: Mapped[str] = mapped_column(String(64))

    import_batches: Mapped[list["ImportBatch"]] = relationship(back_populates="account")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="account")


class ImportBatch(Base):
    __tablename__ = "import_batch"

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"), index=True)
    file_name: Mapped[str] = mapped_column(String(500))
    file_sha256: Mapped[str] = mapped_column(String(64), index=True)
    #: Format of the imported file; tells the sources of transactions apart.
    format_id: Mapped[str] = mapped_column(String(64), default="bank_umsatzuebersicht_v1")
    # Local time as printed in the export (naive).
    exported_at: Mapped[datetime | None] = mapped_column(DateTime())
    # UTC, stored naive.
    imported_at: Mapped[datetime] = mapped_column(DateTime())
    balance_cents: Mapped[int | None] = mapped_column(Integer)
    balance_date: Mapped[date | None] = mapped_column(Date)
    rows_total: Mapped[int] = mapped_column(Integer, default=0)
    rows_new: Mapped[int] = mapped_column(Integer, default=0)
    rows_duplicate: Mapped[int] = mapped_column(Integer, default=0)
    rows_pending_skipped: Mapped[int] = mapped_column(Integer, default=0)

    account: Mapped[Account] = relationship(back_populates="import_batches")
    transactions: Mapped[list["Transaction"]] = relationship(back_populates="import_batch")


class Category(Base):
    __tablename__ = "category"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    parent_id: Mapped[int | None] = mapped_column(ForeignKey("category.id"), index=True)
    kind: Mapped[CategoryKind] = mapped_column(_str_enum(CategoryKind, "category_kind"))
    color: Mapped[str | None] = mapped_column(String(16))
    sort_order: Mapped[int] = mapped_column(Integer, default=0)
    archived: Mapped[bool] = mapped_column(Boolean, default=False)
    #: Whether transactions booked on this category count as running costs.
    running_cost: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    #: Set by the user: replaces the calculated monthly running costs (signed).
    running_cost_manual_cents: Mapped[int | None] = mapped_column(Integer)
    #: The same per year. Stored, because a yearly value is rarely divisible by
    #: twelve; both are set or cleared together.
    running_cost_manual_year_cents: Mapped[int | None] = mapped_column(Integer)

    parent: Mapped["Category | None"] = relationship(
        back_populates="children", remote_side="Category.id"
    )
    children: Mapped[list["Category"]] = relationship(back_populates="parent")


class Rule(Base):
    __tablename__ = "rule"

    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(200))
    category_id: Mapped[int] = mapped_column(ForeignKey("category.id"), index=True)
    priority: Mapped[int] = mapped_column(Integer, default=100)
    active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_from_transaction_id: Mapped[int | None] = mapped_column(
        ForeignKey("transaction.id", ondelete="SET NULL", use_alter=True)
    )

    category: Mapped[Category] = relationship()
    conditions: Mapped[list["RuleCondition"]] = relationship(
        back_populates="rule", cascade="all, delete-orphan", order_by="RuleCondition.id"
    )


class RuleCondition(Base):
    """All conditions of one rule are AND-combined."""

    __tablename__ = "rule_condition"

    id: Mapped[int] = mapped_column(primary_key=True)
    rule_id: Mapped[int] = mapped_column(ForeignKey("rule.id", ondelete="CASCADE"), index=True)
    field: Mapped[RuleField] = mapped_column(_str_enum(RuleField, "rule_field"))
    operator: Mapped[RuleOperator] = mapped_column(_str_enum(RuleOperator, "rule_operator"))
    value: Mapped[str] = mapped_column(Text)

    rule: Mapped[Rule] = relationship(back_populates="conditions")


class Transaction(Base):
    """A booked transaction. Pending ("vorgemerkt") rows are never stored."""

    __tablename__ = "transaction"
    __table_args__ = (
        UniqueConstraint("account_id", "fingerprint", "occurrence"),
        Index("ix_transaction_account_id_booking_date", "account_id", "booking_date"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"))
    import_batch_id: Mapped[int] = mapped_column(ForeignKey("import_batch.id"), index=True)
    booking_date: Mapped[date] = mapped_column(Date)
    value_date: Mapped[date | None] = mapped_column(Date)
    counterparty: Mapped[str] = mapped_column(Text, default="")
    counterparty_iban: Mapped[str | None] = mapped_column(String(64))
    counterparty_bic: Mapped[str | None] = mapped_column(String(32))
    booking_text: Mapped[str] = mapped_column(Text, default="")
    purpose: Mapped[str] = mapped_column(Text, default="")
    purpose_normalized: Mapped[str] = mapped_column(Text, default="")
    amount_cents: Mapped[int] = mapped_column(Integer)
    currency: Mapped[str] = mapped_column(String(3), default="EUR")
    bank_tags: Mapped[str | None] = mapped_column(Text)
    bank_split: Mapped[str | None] = mapped_column(Text)
    fingerprint: Mapped[str] = mapped_column(String(64))
    occurrence: Mapped[int] = mapped_column(Integer, default=1)
    category_id: Mapped[int | None] = mapped_column(
        ForeignKey("category.id", ondelete="SET NULL"), index=True
    )
    category_source: Mapped[CategorySource] = mapped_column(
        _str_enum(CategorySource, "category_source"), default=CategorySource.NONE
    )
    rule_id: Mapped[int | None] = mapped_column(ForeignKey("rule.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(Text)
    raw: Mapped[dict[str, Any]] = mapped_column(JSON)
    #: Set on the parts of a split transaction (ADR 0014). The original keeps its
    #: bank data for the duplicate detection, but only its parts are counted: use
    #: ``counted()`` and ``imported()`` from ``db.repositories.splits`` in queries.
    split_parent_id: Mapped[int | None] = mapped_column(
        ForeignKey("transaction.id", ondelete="CASCADE"), index=True
    )

    account: Mapped[Account] = relationship(back_populates="transactions")
    import_batch: Mapped[ImportBatch] = relationship(back_populates="transactions")
    category: Mapped[Category | None] = relationship()
    rule: Mapped[Rule | None] = relationship(foreign_keys=[rule_id])
    split_parent: Mapped["Transaction | None"] = relationship(
        back_populates="split_parts", remote_side="Transaction.id"
    )
    split_parts: Mapped[list["Transaction"]] = relationship(
        back_populates="split_parent",
        cascade="all, delete-orphan",
        order_by="Transaction.id",
    )

    @property
    def split_total_cents(self) -> int | None:
        """Amount of the original transaction if this is a part of it."""
        return None if self.split_parent is None else self.split_parent.amount_cents


class DeletedTransaction(Base):
    """Remembers a transaction the user deleted, so a later import skips it.

    Only the duplicate key is kept (concept 5.3), no bank data.
    """

    __tablename__ = "deleted_transaction"
    __table_args__ = (UniqueConstraint("account_id", "fingerprint", "occurrence"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    account_id: Mapped[int] = mapped_column(ForeignKey("account.id"))
    fingerprint: Mapped[str] = mapped_column(String(64))
    occurrence: Mapped[int] = mapped_column(Integer)
    deleted_at: Mapped[datetime] = mapped_column(DateTime)
