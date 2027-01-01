"""Listing and searching transactions (concept 7.2)."""

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy import ColumnElement, false, func, or_, select
from sqlalchemy.orm import Session, joinedload

from localledger.db.models import DeletedTransaction, Transaction
from localledger.db.repositories.splits import counted
from localledger.domain.normalize import normalize_text
from localledger.services.errors import InvalidRequestError, NotFoundError

MAX_PAGE_SIZE = 500


class Direction(StrEnum):
    INCOME = "income"
    EXPENSE = "expense"


@dataclass(frozen=True)
class TransactionFilter:
    start: date | None = None
    end: date | None = None
    #: Transactions in any of these categories (already expanded by the caller).
    category_ids: tuple[int, ...] = ()
    #: Include transactions without category (combinable with ``category_ids``).
    uncategorized: bool = False
    text: str | None = None
    direction: Direction | None = None
    account_id: int | None = None
    #: Exact counterparty after normalization (one group of ``counterparty_groups``).
    counterparty: str | None = None


@dataclass(frozen=True)
class TransactionPage:
    items: list[Transaction]
    total: int


@dataclass(frozen=True)
class CounterpartyGroup:
    counterparty: str
    count: int
    total_cents: int
    uncategorized_count: int
    first_date: date
    last_date: date


def _conditions(filters: TransactionFilter) -> list[ColumnElement[bool]]:
    conditions: list[ColumnElement[bool]] = [counted()]
    if filters.start is not None:
        conditions.append(Transaction.booking_date >= filters.start)
    if filters.end is not None:
        conditions.append(Transaction.booking_date <= filters.end)
    if filters.account_id is not None:
        conditions.append(Transaction.account_id == filters.account_id)
    if filters.category_ids or filters.uncategorized:
        options: list[ColumnElement[bool]] = []
        if filters.category_ids:
            options.append(Transaction.category_id.in_(filters.category_ids))
        if filters.uncategorized:
            options.append(Transaction.category_id.is_(None))
        conditions.append(or_(*options) if options else false())
    if filters.direction is Direction.INCOME:
        conditions.append(Transaction.amount_cents > 0)
    elif filters.direction is Direction.EXPENSE:
        conditions.append(Transaction.amount_cents < 0)
    if filters.counterparty is not None:
        conditions.append(
            func.fp_normalize(Transaction.counterparty) == normalize_text(filters.counterparty)
        )
    needle = normalize_text(filters.text)
    if needle:
        conditions.append(
            or_(
                func.fp_normalize(Transaction.counterparty).contains(needle, autoescape=True),
                Transaction.purpose_normalized.contains(needle, autoescape=True),
                func.fp_normalize(Transaction.booking_text).contains(needle, autoescape=True),
                func.fp_normalize(Transaction.note).contains(needle, autoescape=True),
            )
        )
    return conditions


def list_transactions(
    session: Session, filters: TransactionFilter, limit: int = 100, offset: int = 0
) -> TransactionPage:
    """Newest first. ``limit`` is capped at ``MAX_PAGE_SIZE``."""
    conditions = _conditions(filters)
    total = session.scalar(select(func.count(Transaction.id)).where(*conditions)) or 0
    items = session.scalars(
        select(Transaction)
        .where(*conditions)
        .options(joinedload(Transaction.split_parent))
        # Parts stay together, at the position of their original.
        .order_by(
            Transaction.booking_date.desc(),
            func.coalesce(Transaction.split_parent_id, Transaction.id).desc(),
            Transaction.id,
        )
        .limit(max(1, min(limit, MAX_PAGE_SIZE)))
        .offset(max(0, offset))
    )
    return TransactionPage(items=list(items), total=total)


def counterparty_groups(session: Session, filters: TransactionFilter) -> list[CounterpartyGroup]:
    """Transactions grouped by normalized counterparty, most frequent first.

    Helps with categorizing the initial import ("REWE: 87 Umsätze").
    """
    key = func.fp_normalize(Transaction.counterparty)
    rows = session.execute(
        select(
            func.min(Transaction.counterparty),
            func.count(Transaction.id),
            func.sum(Transaction.amount_cents),
            func.sum(func.iif(Transaction.category_id.is_(None), 1, 0)),
            func.min(Transaction.booking_date),
            func.max(Transaction.booking_date),
        )
        .where(*_conditions(filters))
        .group_by(key)
        .order_by(func.count(Transaction.id).desc(), key)
    )
    return [
        CounterpartyGroup(
            counterparty=name,
            count=int(count),
            total_cents=int(total),
            uncategorized_count=int(uncategorized),
            first_date=first,
            last_date=last,
        )
        for name, count, total, uncategorized, first, last in rows
    ]


def get_transaction(session: Session, transaction_id: int) -> Transaction:
    transaction = session.get(Transaction, transaction_id)
    if transaction is None:
        raise NotFoundError(f"Umsatz {transaction_id} existiert nicht.")
    return transaction


def set_note(session: Session, transaction_id: int, note: str | None) -> Transaction:
    transaction = get_transaction(session, transaction_id)
    transaction.note = (note or "").strip() or None
    session.flush()
    return transaction


def delete_transactions(session: Session, transaction_ids: Sequence[int], now: datetime) -> int:
    """Delete transactions for good; later imports of them are skipped as duplicates.

    A split transaction is only deleted as a whole, i.e. together with all its
    parts. Otherwise the remaining parts would not add up to the booked amount.
    """
    found = list(session.scalars(select(Transaction).where(Transaction.id.in_(transaction_ids))))
    missing = set(transaction_ids) - {t.id for t in found}
    if missing:
        raise NotFoundError(f"Umsätze nicht gefunden: {sorted(missing)}")
    selected = {t.id for t in found}
    originals: dict[int, Transaction] = {}
    for transaction in found:
        original = transaction.split_parent or transaction
        if original is not transaction and not selected.issuperset(
            part.id for part in original.split_parts
        ):
            raise InvalidRequestError(
                "Teile einer aufgeteilten Buchung lassen sich nicht einzeln löschen. "
                "Bitte alle Teile auswählen oder die Aufteilung ändern."
            )
        originals[original.id] = original
    for transaction in originals.values():
        session.add(
            DeletedTransaction(
                account_id=transaction.account_id,
                fingerprint=transaction.fingerprint,
                occurrence=transaction.occurrence,
                deleted_at=now,
            )
        )
        session.delete(transaction)
    session.flush()
    return len(found)
