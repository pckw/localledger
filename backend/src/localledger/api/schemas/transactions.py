from datetime import date

from pydantic import Field

from localledger.api.schemas.common import ApiModel
from localledger.domain.enums import CategorySource


class TransactionOut(ApiModel):
    id: int
    account_id: int
    booking_date: date
    value_date: date | None
    counterparty: str
    counterparty_iban: str | None
    booking_text: str
    purpose: str
    amount_cents: int
    currency: str
    category_id: int | None
    category_source: CategorySource
    rule_id: int | None
    note: str | None
    #: Set on the parts of a split transaction: the original and its amount.
    split_parent_id: int | None
    split_total_cents: int | None


class TransactionPageOut(ApiModel):
    items: list[TransactionOut]
    total: int
    limit: int
    offset: int


class TransactionUpdateIn(ApiModel):
    """Only fields that are sent are changed.

    ``category_id``: set by hand (``null`` = explicitly no category).
    ``reset_category``: drop the manual category and categorize automatically.
    """

    category_id: int | None = None
    reset_category: bool = False
    note: str | None = None


class SplitPartIn(ApiModel):
    """``id``: an existing part to keep; without it a new part is added."""

    id: int | None = None
    amount_cents: int
    category_id: int | None = None
    note: str | None = None


class SplitIn(ApiModel):
    """All parts; together they must result in the amount of the transaction."""

    parts: list[SplitPartIn] = Field(max_length=100)


class SplitOut(ApiModel):
    original: TransactionOut
    #: Empty if the transaction is not split.
    parts: list[TransactionOut]


class DeleteTransactionsIn(ApiModel):
    transaction_ids: list[int] = Field(min_length=1)


class BulkCategorizeIn(ApiModel):
    transaction_ids: list[int] = Field(min_length=1)
    category_id: int | None


class CounterpartyGroupOut(ApiModel):
    counterparty: str
    count: int
    total_cents: int
    uncategorized_count: int
    first_date: date
    last_date: date
