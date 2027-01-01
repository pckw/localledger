from datetime import date, datetime
from pathlib import Path

import pytest

from localledger.domain.statement import ParsedStatement
from localledger.importers.base import ImportFormatError
from localledger.importers.registry import decode_export, detect_importer, parse_export
from localledger.importers.umsatzuebersicht import FORMAT_ID, UmsatzuebersichtImporter

FIXTURE = Path(__file__).parent.parent / "fixtures" / "Umsatzübersicht_anonym.csv"

HEADER = (
    "Buchung ;Valuta;Sender / Empfänger;IBAN;BIC;Buchungstext;Verwendungszweck;"
    "Kategorie;Stichwörter;Umsatz geteilt;Betrag;Währung"
)
PREAMBLE = (
    "Allgemeine Informationen;;;;;;;;;;;\n"
    "Konto;Inhaber;Exportdatum;;;;;;;;;\n"
    "123456789;Erika Beispiel;01.02.2026, 08:00:00;;;;;;;;;\n"
    ";;;;;;;;;;;\n"
    "Kontostand;;;;;;;;;;;\n"
    "Saldo;Währung für Saldo;Datum;max. Verfügungsrahmen;Währung;;;;;;;\n"
    "-1.000,01;EUR;01.02.2026;0,00;EUR;;;;;;;\n"
    "Kontoumsätze;;;;;;;;;;;\n"
)


def _csv(*rows: str) -> str:
    return PREAMBLE + HEADER + "\n" + "\n".join(rows) + "\n"


def _row(
    booking: str = "31.01.2026",
    value: str = "31.01.2026",
    amount: str = "-1,00",
    currency: str = "EUR",
    purpose: str = "Test",
) -> str:
    return (
        f"{booking};{value};Händler;n/a;n/a;Lastschrift;{purpose};n/a;n/a;n/a;{amount};{currency}"
    )


@pytest.fixture
def statement() -> ParsedStatement:
    return parse_export(FIXTURE.read_bytes())


def test_fixture_file_starts_with_bom() -> None:
    assert FIXTURE.read_bytes().startswith(b"\xef\xbb\xbf")


def test_fixture_is_detected() -> None:
    text = decode_export(FIXTURE.read_bytes())
    assert detect_importer(text).format_id == FORMAT_ID


def test_metadata(statement: ParsedStatement) -> None:
    assert statement.format_id == FORMAT_ID
    assert statement.account_number == "999999999"
    assert statement.holder == "Tom Test, Lisa Test"
    assert statement.exported_at == datetime(2026, 12, 19, 16, 52, 44)  # noqa: DTZ001 (local time from export)
    assert statement.balance_cents == 523535
    assert statement.balance_currency == "EUR"
    assert statement.balance_date == date(2026, 12, 19)


def test_pending_transactions_are_skipped_and_counted(statement: ParsedStatement) -> None:
    assert statement.pending_skipped == 2
    assert all(t.value_date is not None for t in statement.transactions)
    assert all(
        not (t.purpose or "").startswith("Vorgemerkter Umsatz") for t in statement.transactions
    )


def test_booked_transactions(statement: ParsedStatement) -> None:
    assert len(statement.transactions) == 7
    assert statement.errors == []

    rewe = statement.transactions[0]
    assert rewe.line_number == 12
    assert rewe.booking_date == date(2026, 12, 17)
    assert rewe.value_date == date(2026, 12, 17)
    assert rewe.counterparty == "REWE Markt GmbH"
    assert rewe.booking_text == "Lastschrift (Einzugsermächtigung)"
    assert rewe.purpose == "VISA XXX Hamburg 36,17 EUR 16.12.   10355411"
    assert rewe.amount_cents == -3617
    assert rewe.currency == "EUR"
    # The bank's category is not used, only kept in the raw row.
    assert rewe.raw["Kategorie"] == "Lebensmittel"


def test_placeholders_become_none(statement: ParsedStatement) -> None:
    rewe = statement.transactions[0]
    assert rewe.counterparty_iban is None  # "XXXX"
    assert rewe.counterparty_bic is None  # "XXXX"
    assert rewe.bank_tags is None  # "n/a"
    assert rewe.bank_split is None

    gift = next(t for t in statement.transactions if t.booking_text == "Dauerauftragsgutschrift")
    assert gift.counterparty_iban == "DE02120300000000202051"
    assert gift.counterparty_bic == "BYLADEM1001"


def test_amount_signs_and_thousands(statement: ParsedStatement) -> None:
    by_purpose = {t.purpose: t.amount_cents for t in statement.transactions}
    assert by_purpose["Gehalt Dezember"] == 345678
    assert by_purpose["Miete Dezember Musterstraße 1"] == -125000
    assert by_purpose["netflix"] == 899


def test_identical_transactions_on_same_day_are_both_kept(statement: ParsedStatement) -> None:
    cafe = [t for t in statement.transactions if t.counterparty == "Café Muster"]
    assert len(cafe) == 2
    assert cafe[0].line_number != cafe[1].line_number


def test_raw_keeps_original_values_with_trimmed_column_names(statement: ParsedStatement) -> None:
    raw = statement.transactions[0].raw
    assert raw["Buchung"] == "17.12.2026"  # header "Buchung " is trimmed
    assert raw["IBAN"] == "XXXX"
    assert raw["Betrag"] == "-36,17"


def test_inline_statement_metadata() -> None:
    result = UmsatzuebersichtImporter().parse(_csv(_row()))
    assert result.account_number == "123456789"
    assert result.balance_cents == -100001
    assert len(result.transactions) == 1


def test_file_without_bom_is_accepted() -> None:
    result = parse_export(_csv(_row()).encode("utf-8"))
    assert len(result.transactions) == 1


def test_crlf_line_endings_are_accepted() -> None:
    result = parse_export(_csv(_row(), _row()).replace("\n", "\r\n").encode("utf-8-sig"))
    assert len(result.transactions) == 2
    assert result.errors == []


@pytest.mark.parametrize("value", ["vorgemerkt", "Vorgemerkt", " vorgemerkt "])
def test_pending_marker_is_case_and_space_insensitive(value: str) -> None:
    result = UmsatzuebersichtImporter().parse(_csv(_row(value=value), _row()))
    assert result.pending_skipped == 1
    assert len(result.transactions) == 1


@pytest.mark.parametrize(
    ("row", "message_part"),
    [
        (_row(amount="abc"), "Betrag"),
        (_row(amount="1.23"), "Betrag"),
        (_row(booking="32.01.2026"), "Buchungsdatum"),
        (_row(value="2026-01-31"), "Valutadatum"),
        (_row(currency="USD"), "Währung"),
        ("31.01.2026;31.01.2026;Händler", "Spalten"),
    ],
)
def test_broken_rows_are_reported_and_skipped(row: str, message_part: str) -> None:
    result = UmsatzuebersichtImporter().parse(_csv(_row(purpose="ok 1"), row, _row(purpose="ok 2")))

    assert [t.purpose for t in result.transactions] == ["ok 1", "ok 2"]
    assert len(result.errors) == 1
    error = result.errors[0]
    assert error.line_number == 11  # 8 preamble lines, header on 9, rows from 10
    assert message_part in error.message


def test_blank_lines_are_ignored() -> None:
    result = UmsatzuebersichtImporter().parse(_csv(_row(), "", ";;;;;;;;;;;", _row()))
    assert len(result.transactions) == 2
    assert result.errors == []


def test_header_is_found_regardless_of_position() -> None:
    text = "Zusätzliche Zeile;;;;;;;;;;;\n" + _csv(_row())
    assert len(UmsatzuebersichtImporter().parse(text).transactions) == 1


def test_unknown_format_is_rejected_with_expected_features() -> None:
    with pytest.raises(ImportFormatError) as excinfo:
        parse_export(b"Datum,Betrag\n01.01.2026,1.00\n")
    assert "nicht erkannt" in str(excinfo.value)
    assert "Kontoumsätze" in str(excinfo.value)


def test_missing_account_block_is_not_detected() -> None:
    text = HEADER + "\n" + _row() + "\n"
    assert not UmsatzuebersichtImporter().detect(text)


def test_non_utf8_file_is_rejected() -> None:
    with pytest.raises(ImportFormatError, match="UTF-8"):
        parse_export(_csv(_row()).encode("cp1252"))


def test_parse_without_header_raises() -> None:
    with pytest.raises(ImportFormatError, match="Kopfzeile"):
        UmsatzuebersichtImporter().parse(PREAMBLE)
