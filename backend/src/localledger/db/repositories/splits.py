"""Which rows of ``transaction`` a query is about (ADR 0014).

A split transaction is stored as the original, as imported, plus its parts.
"""

from sqlalchemy import ColumnElement, select
from sqlalchemy.orm import aliased

from localledger.db.models import Transaction


def counted() -> ColumnElement[bool]:
    """Unsplit transactions and parts: everything shown, categorized and summed up."""
    part = aliased(Transaction)
    return Transaction.id.not_in(
        select(part.split_parent_id).where(part.split_parent_id.is_not(None))
    )


def imported() -> ColumnElement[bool]:
    """Transactions as they came from the bank, without parts: for duplicate detection."""
    return Transaction.split_parent_id.is_(None)
