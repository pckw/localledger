"""Queries used by the import service."""

from collections import Counter
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from localledger.db.models import Account, DeletedTransaction, ImportBatch, Transaction
from localledger.db.repositories.splits import imported


def list_accounts(session: Session) -> list[Account]:
    return list(session.scalars(select(Account).order_by(Account.id)))


def fingerprint_counts(session: Session, account_id: int) -> dict[str, int]:
    """How often each fingerprint is known (= highest occurrence).

    Deleted transactions count as known (ADR 0011), so a later import does not bring
    them back.
    """
    counts: dict[str, int] = {}
    for model in (Transaction, DeletedTransaction):
        rows = session.execute(
            select(model.fingerprint, func.max(model.occurrence))
            .where(model.account_id == account_id)
            .group_by(model.fingerprint)
        )
        for fingerprint, count in rows:
            counts[fingerprint] = max(counts.get(fingerprint, 0), count)
    return counts


def imported_file_hashes(session: Session, account_id: int) -> set[str]:
    return set(
        session.scalars(select(ImportBatch.file_sha256).where(ImportBatch.account_id == account_id))
    )


def transactions_between(
    session: Session, account_id: int, start: date, end: date
) -> list[Transaction]:
    return list(
        session.scalars(
            select(Transaction).where(
                imported(),
                Transaction.account_id == account_id,
                Transaction.booking_date >= start,
                Transaction.booking_date <= end,
            )
        )
    )


def other_source_keys(
    session: Session, account_id: int, format_id: str
) -> Counter[tuple[date, int]]:
    """(booking date, amount) of transactions imported from another format."""
    rows = session.execute(
        select(Transaction.booking_date, Transaction.amount_cents)
        .join(ImportBatch, Transaction.import_batch_id == ImportBatch.id)
        .where(imported(), Transaction.account_id == account_id, ImportBatch.format_id != format_id)
    )
    return Counter((booking_date, amount) for booking_date, amount in rows)


def other_source_transactions(
    session: Session, account_id: int, format_id: str
) -> list[Transaction]:
    return list(
        session.scalars(
            select(Transaction)
            .join(ImportBatch, Transaction.import_batch_id == ImportBatch.id)
            .where(
                imported(), Transaction.account_id == account_id, ImportBatch.format_id != format_id
            )
            .order_by(Transaction.id)
        )
    )


def booking_dates(session: Session, account_id: int) -> list[date]:
    return list(
        session.scalars(
            select(Transaction.booking_date).where(Transaction.account_id == account_id).distinct()
        )
    )
