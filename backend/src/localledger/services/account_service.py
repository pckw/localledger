"""Accounts and import history."""

from dataclasses import dataclass
from datetime import date

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from localledger.db.models import Account, ImportBatch, Transaction
from localledger.db.repositories.splits import counted
from localledger.services.errors import InvalidRequestError, NotFoundError


@dataclass(frozen=True)
class AccountOverview:
    account: Account
    transaction_count: int
    #: Balance from the most recent export.
    balance_cents: int | None
    balance_date: date | None


def get_account(session: Session, account_id: int) -> Account:
    account = session.get(Account, account_id)
    if account is None:
        raise NotFoundError(f"Konto {account_id} existiert nicht.")
    return account


def list_accounts(session: Session) -> list[AccountOverview]:
    result: list[AccountOverview] = []
    for account in session.scalars(select(Account).order_by(Account.id)):
        count = session.scalar(
            select(func.count(Transaction.id)).where(
                counted(), Transaction.account_id == account.id
            )
        )
        latest = session.scalars(
            select(ImportBatch)
            .where(ImportBatch.account_id == account.id, ImportBatch.balance_date.is_not(None))
            .order_by(
                ImportBatch.balance_date.desc(),
                ImportBatch.exported_at.desc(),
                ImportBatch.id.desc(),
            )
            .limit(1)
        ).first()
        result.append(
            AccountOverview(
                account=account,
                transaction_count=count or 0,
                balance_cents=latest.balance_cents if latest else None,
                balance_date=latest.balance_date if latest else None,
            )
        )
    return result


def update_account(
    session: Session,
    account_id: int,
    name: str | None = None,
) -> Account:
    account = get_account(session, account_id)
    if name is not None:
        cleaned = " ".join(name.split())
        if not cleaned:
            raise InvalidRequestError("Der Kontoname darf nicht leer sein.")
        account.name = cleaned
    session.flush()
    return account


def import_history(session: Session) -> list[ImportBatch]:
    return list(
        session.scalars(
            select(ImportBatch).order_by(ImportBatch.imported_at.desc(), ImportBatch.id.desc())
        )
    )
