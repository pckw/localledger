"""Splitting a transaction into several ones (ADR 0014).

The parts share date, counterparty and purpose with the original and have their
own amount, category and note. They always add up to the booked amount.

Functions here do not commit; the caller owns the transaction.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from localledger.db.models import Transaction
from localledger.domain.enums import CategorySource
from localledger.services.category_service import get_category
from localledger.services.errors import InvalidRequestError
from localledger.services.transaction_service import get_transaction

MIN_PARTS = 2


@dataclass(frozen=True)
class SplitPart:
    amount_cents: int
    category_id: int | None = None
    note: str | None = None
    #: An existing part to change; ``None`` adds a new one.
    id: int | None = None


def get_original(session: Session, transaction_id: int) -> Transaction:
    """The transaction itself, or the original if the id belongs to a part."""
    transaction = get_transaction(session, transaction_id)
    return transaction.split_parent or transaction


def _validate(session: Session, original: Transaction, parts: Sequence[SplitPart]) -> None:
    if len(parts) < MIN_PARTS:
        raise InvalidRequestError("Eine Aufteilung braucht mindestens zwei Teile.")
    if any(part.amount_cents == 0 for part in parts):
        raise InvalidRequestError("Jeder Teil braucht einen Betrag.")
    if sum(part.amount_cents for part in parts) != original.amount_cents:
        raise InvalidRequestError("Die Teile ergeben zusammen nicht den Betrag der Buchung.")
    ids = [part.id for part in parts if part.id is not None]
    if len(ids) != len(set(ids)) or not {p.id for p in original.split_parts}.issuperset(ids):
        raise InvalidRequestError("Die Aufteilung wurde inzwischen geändert. Bitte neu öffnen.")
    for category_id in {part.category_id for part in parts if part.category_id is not None}:
        get_category(session, category_id)


def _new_part(original: Transaction, number: int) -> Transaction:
    return Transaction(
        account_id=original.account_id,
        import_batch_id=original.import_batch_id,
        booking_date=original.booking_date,
        value_date=original.value_date,
        counterparty=original.counterparty,
        counterparty_iban=original.counterparty_iban,
        counterparty_bic=original.counterparty_bic,
        booking_text=original.booking_text,
        purpose=original.purpose,
        purpose_normalized=original.purpose_normalized,
        currency=original.currency,
        # Only fills the unique key; an imported row never has such a fingerprint.
        fingerprint=f"split:{original.id}",
        occurrence=number,
        category_id=None,
        category_source=CategorySource.NONE,
        raw={},
    )


def save_split(session: Session, transaction_id: int, parts: Sequence[SplitPart]) -> Transaction:
    """Split a transaction or change its parts; returns the original.

    Existing parts that are not in ``parts`` are removed. A category chosen here
    counts as set by hand; an unchanged one keeps its source.
    """
    original = get_original(session, transaction_id)
    _validate(session, original, parts)
    existing = {part.id: part for part in original.split_parts}
    next_number = max((part.occurrence for part in existing.values()), default=0) + 1
    result: list[Transaction] = []
    for data in parts:
        if data.id is not None:
            part = existing[data.id]
        else:
            part = _new_part(original, next_number)
            next_number += 1
        part.amount_cents = data.amount_cents
        part.note = (data.note or "").strip() or None
        if part.category_id != data.category_id:
            part.category_id = data.category_id
            part.category_source = CategorySource.MANUAL
            part.rule_id = None
        result.append(part)
    original.split_parts = result
    session.flush()
    return original


def remove_split(session: Session, transaction_id: int) -> Transaction:
    """Undo a split: the original counts again, with the category it had before."""
    original = get_original(session, transaction_id)
    if not original.split_parts:
        raise InvalidRequestError("Die Buchung ist nicht aufgeteilt.")
    original.split_parts = []
    session.flush()
    return original
