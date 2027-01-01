from datetime import date

from localledger.api.schemas.common import ApiModel


class AccountOut(ApiModel):
    id: int
    account_number: str
    name: str
    holder: str | None
    currency: str
    transaction_count: int
    balance_cents: int | None
    balance_date: date | None


class AccountUpdateIn(ApiModel):
    name: str | None = None
