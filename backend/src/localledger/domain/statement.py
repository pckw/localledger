"""Bank-format independent result of parsing an account statement export."""

from dataclasses import dataclass, field
from datetime import date, datetime


@dataclass(frozen=True)
class ParsedTransaction:
    """One booked transaction as read from the export (not yet persisted).

    Placeholder values like ``n/a`` or masked ``XXXX`` are already ``None``.
    """

    line_number: int
    booking_date: date
    value_date: date | None
    counterparty: str | None
    counterparty_iban: str | None
    counterparty_bic: str | None
    booking_text: str | None
    purpose: str | None
    amount_cents: int
    currency: str
    bank_tags: str | None
    bank_split: str | None
    raw: dict[str, str]


@dataclass(frozen=True)
class RowError:
    """A data row that could not be parsed; it is skipped, not fatal."""

    line_number: int
    message: str


@dataclass(frozen=True)
class ParsedStatement:
    format_id: str
    account_number: str
    holder: str | None
    exported_at: datetime | None
    balance_cents: int | None
    balance_currency: str | None
    balance_date: date | None
    transactions: list[ParsedTransaction] = field(default_factory=list)
    pending_skipped: int = 0
    errors: list[RowError] = field(default_factory=list)
