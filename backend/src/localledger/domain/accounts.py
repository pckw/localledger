"""Comparing account identifiers of different export formats."""

import re

_GERMAN_IBAN = re.compile(r"DE\d{20}")


def account_key(value: str) -> str:
    """The account number of a German IBAN, else the value without blanks.

    A German IBAN is ``DE`` + 2 check digits + 8 digits bank code + the 10 digit
    account number (padded with zeros). Some exports name the account number
    only, so both forms have to compare equal.
    """
    compact = "".join(value.split()).upper()
    if _GERMAN_IBAN.fullmatch(compact):
        return compact[-10:].lstrip("0") or "0"
    return compact


def same_account(first: str, second: str) -> bool:
    return account_key(first) == account_key(second)
