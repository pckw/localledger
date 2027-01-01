from fastapi import APIRouter

from localledger.api.deps import SessionDep
from localledger.api.schemas.accounts import AccountOut, AccountUpdateIn
from localledger.services import account_service
from localledger.services.account_service import AccountOverview

router = APIRouter(prefix="/accounts", tags=["accounts"])


def _out(overview: AccountOverview) -> AccountOut:
    account = overview.account
    return AccountOut(
        id=account.id,
        account_number=account.account_number,
        name=account.name,
        holder=account.holder,
        currency=account.currency,
        transaction_count=overview.transaction_count,
        balance_cents=overview.balance_cents,
        balance_date=overview.balance_date,
    )


@router.get("")
def list_accounts(session: SessionDep) -> list[AccountOut]:
    """Accounts with balance from the latest export (exactly one in the MVP)."""
    return [_out(o) for o in account_service.list_accounts(session)]


@router.patch("/{account_id}")
def update_account(account_id: int, body: AccountUpdateIn, session: SessionDep) -> AccountOut:
    account_service.update_account(session, account_id, name=body.name)
    session.commit()
    return next(
        _out(o) for o in account_service.list_accounts(session) if o.account.id == account_id
    )
