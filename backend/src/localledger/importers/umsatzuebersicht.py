"""Importer for the bank's "Umsatzübersicht" CSV export (concept chapter 2).

Layout: several ``;``-separated blocks (general info, balance, transactions),
all padded to the same column count. The transaction table starts after a
header row beginning with ``Buchung``. Newest transactions come first.
"""

import csv
import io
from datetime import date, datetime

from localledger.domain.money import AmountFormatError, parse_german_amount
from localledger.domain.statement import ParsedStatement, ParsedTransaction, RowError
from localledger.importers.base import ImportFormatError

FORMAT_ID = "bank_umsatzuebersicht_v1"

COL_BOOKING = "Buchung"
COL_VALUE = "Valuta"
COL_COUNTERPARTY = "Sender / Empfänger"
COL_IBAN = "IBAN"
COL_BIC = "BIC"
COL_BOOKING_TEXT = "Buchungstext"
COL_PURPOSE = "Verwendungszweck"
COL_TAGS = "Stichwörter"
COL_SPLIT = "Umsatz geteilt"
COL_AMOUNT = "Betrag"
COL_CURRENCY = "Währung"

REQUIRED_COLUMNS = (
    COL_BOOKING,
    COL_VALUE,
    COL_COUNTERPARTY,
    COL_IBAN,
    COL_BIC,
    COL_BOOKING_TEXT,
    COL_PURPOSE,
    COL_TAGS,
    COL_SPLIT,
    COL_AMOUNT,
    COL_CURRENCY,
)

PENDING_MARKER = "vorgemerkt"
SUPPORTED_CURRENCY = "EUR"
_EMPTY_MARKERS = {"", "n/a"}
_DATE_FORMAT = "%d.%m.%Y"
_EXPORT_TIMESTAMP_FORMAT = "%d.%m.%Y, %H:%M:%S"


def _raw_rows(text: str) -> list[list[str]]:
    return list(csv.reader(io.StringIO(text), delimiter=";"))


def _stripped(rows: list[list[str]]) -> list[list[str]]:
    return [[cell.strip() for cell in row] for row in rows]


def _blank(row: list[str]) -> bool:
    return not any(row)


def _optional(value: str | None) -> str | None:
    """Map placeholders (``n/a``, empty) to None."""
    if value is None or value.lower() in _EMPTY_MARKERS:
        return None
    return value


def _optional_masked(value: str | None) -> str | None:
    """Like ``_optional``, but also maps masked bank data (``XXXX``) to None."""
    value = _optional(value)
    if value is not None and set(value) == {"X"}:
        return None
    return value


def _parse_date(value: str) -> date:
    return datetime.strptime(value, _DATE_FORMAT).date()  # noqa: DTZ007 (pure date)


def _find_header(rows: list[list[str]]) -> int | None:
    for index, row in enumerate(rows):
        if row and row[0] == COL_BOOKING and set(REQUIRED_COLUMNS) <= set(row):
            return index
    return None


def _key_value_block(rows: list[list[str]], first_column: str) -> dict[str, str]:
    """Read a metadata block: a header row starting with ``first_column`` plus one value row."""
    for index, row in enumerate(rows[:-1]):
        if row and row[0] == first_column:
            values = rows[index + 1]
            return {name: value for name, value in zip(row, values, strict=False) if name}
    return {}


class UmsatzuebersichtImporter:
    format_id = FORMAT_ID
    description = (
        "Umsatzübersicht als CSV (UTF-8, Trennzeichen Semikolon) mit den Blöcken "
        "„Konto;Inhaber;Exportdatum“ und „Kontoumsätze“ und einer Kopfzeile mit den Spalten "
        + ", ".join(REQUIRED_COLUMNS)
    )

    def detect(self, text: str) -> bool:
        rows = _stripped(_raw_rows(text))
        return _find_header(rows) is not None and bool(_key_value_block(rows, "Konto"))

    def parse(self, text: str) -> ParsedStatement:
        raw_rows = _raw_rows(text)
        rows = _stripped(raw_rows)
        header_index = _find_header(rows)
        if header_index is None:
            raise ImportFormatError(
                "Keine Kopfzeile der Umsätze gefunden. Erwartet: " + ";".join(REQUIRED_COLUMNS)
            )

        account = _key_value_block(rows[:header_index], "Konto")
        account_number = account.get("Konto", "")
        if not account_number:
            raise ImportFormatError("Kontonummer („Konto“) fehlt in der Datei.")

        balance = _key_value_block(rows[:header_index], "Saldo")
        balance_cents, balance_currency, balance_date = self._parse_balance(balance)

        header = rows[header_index]
        column = {name: position for position, name in enumerate(header) if name}

        transactions: list[ParsedTransaction] = []
        errors: list[RowError] = []
        pending = 0
        # csv.reader rows map 1:1 to lines here (no quoted line breaks in this format).
        for offset, row in enumerate(rows[header_index + 1 :]):
            line_number = header_index + offset + 2
            raw_row = raw_rows[header_index + 1 + offset]
            if _blank(row):
                continue
            if len(row) < len(header):
                errors.append(
                    RowError(
                        line_number,
                        f"Zeile hat {len(row)} statt {len(header)} Spalten.",
                    )
                )
                continue
            values = {name: row[position] for name, position in column.items()}
            if values[COL_VALUE].lower() == PENDING_MARKER:
                pending += 1
                continue
            raw = {name: raw_row[position] for name, position in column.items()}
            try:
                transactions.append(self._parse_transaction(line_number, values, raw))
            except ValueError as exc:
                errors.append(RowError(line_number, str(exc)))

        exported_at = None
        if exported := account.get("Exportdatum"):
            try:
                exported_at = datetime.strptime(exported, _EXPORT_TIMESTAMP_FORMAT)  # noqa: DTZ007
            except ValueError:
                exported_at = None

        return ParsedStatement(
            format_id=FORMAT_ID,
            account_number=account_number,
            holder=_optional(account.get("Inhaber")),
            exported_at=exported_at,
            balance_cents=balance_cents,
            balance_currency=balance_currency,
            balance_date=balance_date,
            transactions=transactions,
            pending_skipped=pending,
            errors=errors,
        )

    @staticmethod
    def _parse_balance(
        balance: dict[str, str],
    ) -> tuple[int | None, str | None, date | None]:
        try:
            cents = parse_german_amount(balance["Saldo"]) if balance.get("Saldo") else None
            balance_date = _parse_date(balance["Datum"]) if balance.get("Datum") else None
        except ValueError:
            return None, None, None
        return cents, _optional(balance.get("Währung für Saldo")), balance_date

    @staticmethod
    def _parse_transaction(
        line_number: int, values: dict[str, str], raw: dict[str, str]
    ) -> ParsedTransaction:
        try:
            booking_date = _parse_date(values[COL_BOOKING])
        except ValueError:
            raise ValueError(f"Ungültiges Buchungsdatum: {values[COL_BOOKING]!r}") from None
        value_date = None
        if raw_value_date := _optional(values[COL_VALUE]):
            try:
                value_date = _parse_date(raw_value_date)
            except ValueError:
                raise ValueError(f"Ungültiges Valutadatum: {raw_value_date!r}") from None
        try:
            amount_cents = parse_german_amount(values[COL_AMOUNT])
        except AmountFormatError:
            raise ValueError(f"Ungültiger Betrag: {values[COL_AMOUNT]!r}") from None
        currency = values[COL_CURRENCY]
        if currency != SUPPORTED_CURRENCY:
            raise ValueError(f"Nicht unterstützte Währung: {currency!r} (nur EUR)")

        return ParsedTransaction(
            line_number=line_number,
            booking_date=booking_date,
            value_date=value_date,
            counterparty=_optional(values[COL_COUNTERPARTY]),
            counterparty_iban=_optional_masked(values[COL_IBAN]),
            counterparty_bic=_optional_masked(values[COL_BIC]),
            booking_text=_optional(values[COL_BOOKING_TEXT]),
            purpose=_optional(values[COL_PURPOSE]),
            amount_cents=amount_cents,
            currency=currency,
            bank_tags=_optional(values[COL_TAGS]),
            bank_split=_optional(values[COL_SPLIT]),
            raw=raw,
        )
