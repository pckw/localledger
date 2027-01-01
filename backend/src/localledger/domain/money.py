"""Money helpers: amounts are integer cents (ADR 0005), never float."""

import re
from decimal import Decimal

# German format: optional sign, optional thousands dots, decimal comma, max. 2 decimals.
_GERMAN_AMOUNT = re.compile(r"^[+-]?(?:\d{1,3}(?:\.\d{3})+|\d+)(?:,\d{1,2})?$")


class AmountFormatError(ValueError):
    """Raised when a string is not a valid German-formatted amount."""


def parse_german_amount(text: str) -> int:
    """Parse ``"-1.234,56"`` into ``-123456`` cents.

    Accepts thousands separators (dots), a decimal comma and up to two
    decimal places. Anything else raises ``AmountFormatError``.
    """
    candidate = text.strip()
    if not _GERMAN_AMOUNT.fullmatch(candidate):
        raise AmountFormatError(f"Ungültiger Betrag: {text!r}")
    value = Decimal(candidate.replace(".", "").replace(",", "."))
    return int(value * 100)
