"""Reader for the CSV export ("Buchungsliste") of the app Finanzblick.

One ``;``-separated table with a header row. Unlike a bank export it may contain
several accounts and carries the user's own categories, so it is not a
``BankImporter`` but has its own import flow (ADR 0012).
"""

import csv
import io
from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import date, datetime

from localledger.domain.money import AmountFormatError, parse_german_amount
from localledger.domain.statement import ParsedTransaction, RowError
from localledger.importers.base import ImportFormatError

FORMAT_ID = "finanzblick_v1"

COL_BOOKING = "Buchungsdatum"
COL_VALUE = "Wertstellungsdatum"
COL_COUNTERPARTY = "Empfaenger"
COL_PURPOSE = "Verwendungszweck"
COL_BOOKING_TEXT = "Buchungstext"
COL_AMOUNT = "Betrag"
COL_BIC = "BIC"
COL_CATEGORY = "Kategorie"
COL_ACCOUNT = "Konto"
COL_NOTE = "Notiz"
COL_TAGS = "Schlagworte"
COL_PARENT = "ParentKategorie"
COL_TRANSFER = "Umbuchung"
COL_SPLIT = "Splitbuchung"

REQUIRED_COLUMNS = (
    COL_BOOKING,
    COL_COUNTERPARTY,
    COL_PURPOSE,
    COL_BOOKING_TEXT,
    COL_AMOUNT,
    COL_CATEGORY,
    COL_ACCOUNT,
    COL_PARENT,
)


@dataclass(frozen=True)
class FinanzblickRow:
    #: Own account (usually an IBAN).
    account: str
    transaction: ParsedTransaction
    category: str | None
    parent_category: str | None
    note: str | None
    is_split: bool


@dataclass(frozen=True)
class FinanzblickExport:
    rows: list[FinanzblickRow] = field(default_factory=list)
    errors: list[RowError] = field(default_factory=list)


def is_finanzblick_header(header: list[str]) -> bool:
    return set(REQUIRED_COLUMNS) <= {cell.strip() for cell in header}


def parse_finanzblick(text: str) -> FinanzblickExport:
    reader = csv.reader(io.StringIO(text, newline=""), delimiter=";")
    header = [cell.strip() for cell in next(reader, [])]
    if not is_finanzblick_header(header):
        raise ImportFormatError(
            "Das ist kein Finanzblick-Export. Erwartet wird eine CSV-Datei mit den Spalten "
            + ", ".join(REQUIRED_COLUMNS)
            + "."
        )
    # The column with the counterparty's IBAN sits before "BIC"; its title varies.
    iban_position = header.index(COL_BIC) - 1 if COL_BIC in header else None

    export = FinanzblickExport()
    for cells in reader:
        line_number = reader.line_num
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) < len(header):
            message = f"Zeile hat {len(cells)} statt {len(header)} Spalten."
            export.errors.append(RowError(line_number, message))
            continue
        raw = dict(zip(header, cells, strict=False))
        values = {name: value.strip() for name, value in raw.items()}
        iban = cells[iban_position].strip() if iban_position is not None else ""
        try:
            export.rows.append(_parse_row(line_number, values, raw, iban))
        except ValueError as exc:
            export.errors.append(RowError(line_number, str(exc)))
    return export


def _date(value: str, label: str) -> date:
    try:
        return datetime.strptime(value, "%d.%m.%Y").date()  # noqa: DTZ007 (pure date)
    except ValueError:
        raise ValueError(f"Ungültiges {label}: {value!r}") from None


def _parse_row(
    line_number: int, values: Mapping[str, str], raw: dict[str, str], iban: str
) -> FinanzblickRow:
    if not values[COL_ACCOUNT]:
        raise ValueError("Die Spalte „Konto“ ist leer.")
    booking_date = _date(values[COL_BOOKING], "Buchungsdatum")
    value_date = None
    if values.get(COL_VALUE):
        value_date = _date(values[COL_VALUE], "Wertstellungsdatum")
    try:
        amount_cents = parse_german_amount(values[COL_AMOUNT])
    except AmountFormatError:
        raise ValueError(f"Ungültiger Betrag: {values[COL_AMOUNT]!r}") from None
    category = values[COL_CATEGORY] or None
    return FinanzblickRow(
        account=values[COL_ACCOUNT],
        transaction=ParsedTransaction(
            line_number=line_number,
            booking_date=booking_date,
            value_date=value_date,
            counterparty=values[COL_COUNTERPARTY] or None,
            counterparty_iban=iban or None,
            counterparty_bic=values.get(COL_BIC) or None,
            booking_text=values[COL_BOOKING_TEXT] or None,
            purpose=values[COL_PURPOSE] or None,
            amount_cents=amount_cents,
            currency="EUR",
            bank_tags=values.get(COL_TAGS) or None,
            bank_split=None,
            raw=raw,
        ),
        category=category,
        parent_category=(values[COL_PARENT] or None) if category else None,
        note=values.get(COL_NOTE) or None,
        is_split=values.get(COL_SPLIT, "").lower() == "true",
    )
