from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path

import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from localledger.db.models import Account, ImportBatch, Transaction
from localledger.domain.enums import CategorySource
from localledger.services import import_service
from localledger.services.import_service import (
    ImportFile,
    ImportRejectedError,
    commit_import,
    preview_import,
)

FIXTURE = Path(__file__).parent.parent / "fixtures" / "Umsatzübersicht_anonym.csv"
ACCOUNT = "123456789"
HEADER = (
    "Buchung ;Valuta;Sender / Empfänger;IBAN;BIC;Buchungstext;Verwendungszweck;"
    "Kategorie;Stichwörter;Umsatz geteilt;Betrag;Währung"
)


@dataclass(frozen=True)
class Row:
    day: date
    amount: str
    counterparty: str = "Händler"
    purpose: str = "Einkauf"
    value: str | None = None  # None = same as booking date

    def line(self) -> str:
        booking = self.day.strftime("%d.%m.%Y")
        value = booking if self.value is None else self.value
        return (
            f"{booking};{value};{self.counterparty};n/a;n/a;Lastschrift;{self.purpose};"
            f"n/a;n/a;n/a;{self.amount};EUR"
        )


def export(rows: list[Row], account: str = ACCOUNT, exported: str = "31.12.2026") -> bytes:
    """Build an export like the bank does: newest first, UTF-8 with BOM."""
    ordered = sorted(rows, key=lambda r: r.day, reverse=True)
    text = (
        "Allgemeine Informationen;;;;;;;;;;;\n"
        "Konto;Inhaber;Exportdatum;;;;;;;;;\n"
        f"{account};Erika Beispiel;{exported}, 10:00:00;;;;;;;;;\n"
        ";;;;;;;;;;;\n"
        "Kontostand;;;;;;;;;;;\n"
        "Saldo;Währung für Saldo;Datum;;;;;;;;;\n"
        "100,00;EUR;31.12.2026;;;;;;;;;\n"
        "Kontoumsätze;;;;;;;;;;;\n" + HEADER + "\n" + "\n".join(r.line() for r in ordered) + "\n"
    )
    return text.encode("utf-8-sig")


def daily_rows(start: date, end: date) -> list[Row]:
    """One distinct transaction per day, plus a recurring identical coffee every Monday twice."""
    rows: list[Row] = []
    day = start
    while day <= end:
        rows.append(Row(day, f"-{day.day},{day.month:02d}", purpose=f"Einkauf {day.isoformat()}"))
        if day.weekday() == 0:
            rows += [Row(day, "-3,50", "Café"), Row(day, "-3,50", "Café")]
        day += timedelta(days=1)
    return rows


def count(session: Session, model: type[object]) -> int:
    return session.scalar(select(func.count()).select_from(model)) or 0


def test_first_import_creates_account_and_transactions(session: Session) -> None:
    files = [ImportFile("Umsatzübersicht_anonym.csv", FIXTURE.read_bytes())]

    preview = preview_import(session, files)
    assert preview.can_commit
    assert not preview.account_exists
    assert preview.account_number == "999999999"
    assert (preview.new_count, preview.duplicate_count, preview.pending_skipped) == (7, 0, 2)
    assert count(session, Account) == 0  # preview writes nothing

    fixed = datetime(2026, 12, 19, 12, 0)  # noqa: DTZ001 (naive UTC, as stored)
    result = commit_import(session, files, account_name="Mein Giro", now=lambda: fixed)

    assert result.new_count == 7
    account = session.get(Account, result.account_id)
    assert account is not None
    assert (account.name, account.account_number, account.holder) == (
        "Mein Giro",
        "999999999",
        "Tom Test, Lisa Test",
    )
    assert account.import_format == "bank_umsatzuebersicht_v1"

    batch = session.scalars(select(ImportBatch)).one()
    assert batch.file_name == "Umsatzübersicht_anonym.csv"
    assert batch.imported_at == fixed
    assert batch.exported_at == datetime(2026, 12, 19, 16, 52, 44)  # noqa: DTZ001
    assert batch.balance_cents == 523535
    assert (batch.rows_total, batch.rows_new, batch.rows_duplicate) == (9, 7, 0)
    assert batch.rows_pending_skipped == 2

    rewe = session.scalars(
        select(Transaction).where(Transaction.counterparty == "REWE Markt GmbH")
    ).one()
    assert rewe.amount_cents == -3617
    assert rewe.purpose_normalized == "visa xxx hamburg 36,17 eur 16.12. 10355411"
    # The bank's category "Lebensmittel" is ignored; no rules yet.
    assert (rewe.category_id, rewe.category_source) == (None, CategorySource.NONE)
    assert rewe.counterparty_iban is None

    cafe = session.scalars(
        select(Transaction.occurrence).where(Transaction.counterparty == "Café Muster")
    ).all()
    assert sorted(cafe) == [1, 2]


def test_default_account_name(session: Session) -> None:
    commit_import(session, [ImportFile("a.csv", export([Row(date(2026, 1, 5), "-1,00")]))])
    assert session.scalars(select(Account.name)).one() == "Girokonto"


def test_importing_same_file_twice_adds_nothing(session: Session) -> None:
    files = [ImportFile("Umsatzübersicht_anonym.csv", FIXTURE.read_bytes())]
    commit_import(session, files)

    preview = preview_import(session, files)
    assert preview.files[0].already_imported
    assert (preview.new_count, preview.duplicate_count) == (0, 7)
    assert preview.can_commit  # allowed, only a hint

    result = commit_import(session, files)
    assert result.new_count == 0
    assert count(session, Transaction) == 7
    second_batch = session.get(ImportBatch, result.batch_ids[0])
    assert second_batch is not None
    assert (second_batch.rows_new, second_batch.rows_duplicate) == (0, 7)


def test_two_years_in_overlapping_files(session: Session) -> None:
    all_rows = daily_rows(date(2025, 1, 1), date(2026, 12, 31))
    # Half-year exports, each overlapping the previous one by about a month.
    windows = [
        (date(2025, 1, 1), date(2025, 7, 31)),
        (date(2025, 7, 1), date(2026, 1, 31)),
        (date(2026, 1, 1), date(2026, 7, 31)),
        (date(2026, 7, 1), date(2026, 12, 31)),
    ]
    files = [
        ImportFile(f"Umsatzübersicht_{i}.csv", export([r for r in all_rows if a <= r.day <= b]))
        for i, (a, b) in enumerate(windows)
    ]

    preview = preview_import(session, files)
    assert preview.new_count == len(all_rows)
    assert preview.duplicate_count > 0
    assert preview.gaps == []
    assert (preview.period_start, preview.period_end) == (date(2025, 1, 1), date(2026, 12, 31))
    assert preview.possible_duplicates == []

    result = commit_import(session, files)
    assert result.new_count == len(all_rows)
    assert count(session, Transaction) == len(all_rows)
    assert len(result.batch_ids) == 4

    # Importing everything again in a different order adds nothing.
    assert commit_import(session, list(reversed(files))).new_count == 0


def test_overlapping_files_in_reverse_order(session: Session) -> None:
    all_rows = daily_rows(date(2026, 1, 1), date(2026, 3, 31))
    early = export([r for r in all_rows if r.day <= date(2026, 2, 28)])
    late = export([r for r in all_rows if r.day >= date(2026, 2, 1)])

    result = commit_import(session, [ImportFile("spät.csv", late), ImportFile("früh.csv", early)])
    assert result.new_count == len(all_rows)


def test_identical_transactions_same_day(session: Session) -> None:
    day = date(2026, 3, 2)
    one_coffee = export([Row(day, "-3,50", "Café")])
    two_coffees = export([Row(day, "-3,50", "Café"), Row(day, "-3,50", "Café")])

    assert commit_import(session, [ImportFile("1.csv", one_coffee)]).new_count == 1
    # DB has the fingerprint once, file twice -> exactly one new.
    preview = preview_import(session, [ImportFile("2.csv", two_coffees)])
    assert (preview.new_count, preview.duplicate_count) == (1, 1)
    assert commit_import(session, [ImportFile("2.csv", two_coffees)]).new_count == 1
    assert commit_import(session, [ImportFile("3.csv", two_coffees)]).new_count == 0
    assert sorted(session.scalars(select(Transaction.occurrence))) == [1, 2]


def test_identical_transactions_in_overlapping_files_of_one_run(session: Session) -> None:
    day = date(2026, 3, 2)
    two = export([Row(day, "-3,50", "Café"), Row(day, "-3,50", "Café")])
    one = export([Row(day, "-3,50", "Café"), Row(date(2026, 3, 3), "-1,00")])

    result = commit_import(session, [ImportFile("a.csv", two), ImportFile("b.csv", one)])
    assert result.new_count == 3


def test_foreign_account_is_rejected(session: Session) -> None:
    commit_import(session, [ImportFile("mein.csv", export([Row(date(2026, 1, 5), "-1,00")]))])
    foreign = [ImportFile("fremd.csv", export([Row(date(2026, 1, 6), "-2,00")], account="555"))]

    preview = preview_import(session, foreign)
    assert not preview.can_commit
    assert "Konto 555" in preview.problems[0]
    assert ACCOUNT in preview.problems[0]

    with pytest.raises(ImportRejectedError):
        commit_import(session, foreign)
    assert count(session, Transaction) == 1
    assert count(session, ImportBatch) == 1


def test_first_run_with_two_accounts_is_rejected(session: Session) -> None:
    files = [
        ImportFile("a.csv", export([Row(date(2026, 1, 5), "-1,00")])),
        ImportFile("b.csv", export([Row(date(2026, 1, 6), "-1,00")], account="555")),
    ]
    preview = preview_import(session, files)
    assert not preview.can_commit
    assert "verschiedenen Konten" in preview.problems[0]
    with pytest.raises(ImportRejectedError):
        commit_import(session, files)
    assert count(session, Account) == 0


def test_unreadable_file_blocks_import(session: Session) -> None:
    files = [
        ImportFile("ok.csv", export([Row(date(2026, 1, 5), "-1,00")])),
        ImportFile("kaputt.csv", b"Datum,Betrag\n"),
    ]
    preview = preview_import(session, files)
    assert preview.files[1].fatal_error
    assert not preview.can_commit
    assert preview.problems[0].startswith("kaputt.csv:")


def test_no_files(session: Session) -> None:
    assert not preview_import(session, []).can_commit


def test_row_errors_and_pending_are_reported(session: Session) -> None:
    rows = [
        Row(date(2026, 1, 5), "-1,00"),
        Row(date(2026, 1, 6), "kaputt"),
        Row(date(2026, 1, 7), "-5,00", value="vorgemerkt"),
    ]
    preview = preview_import(session, [ImportFile("a.csv", export(rows))])
    assert (preview.new_count, preview.error_count, preview.pending_skipped) == (1, 1, 1)
    assert preview.files[0].rows_total == 3
    assert preview.can_commit
    assert commit_import(session, [ImportFile("a.csv", export(rows))]).new_count == 1


def test_gaps_are_reported(session: Session) -> None:
    files = [
        ImportFile("jan.csv", export([Row(date(2026, 1, 5), "-1,00")])),
        ImportFile("apr.csv", export([Row(date(2026, 4, 5), "-1,00")])),
    ]
    assert preview_import(session, files).gaps == [(2026, 2), (2026, 3)]


def test_gaps_consider_existing_transactions(session: Session) -> None:
    commit_import(session, [ImportFile("feb.csv", export([Row(date(2026, 2, 5), "-1,00")]))])
    files = [ImportFile("mar.csv", export([Row(date(2026, 3, 5), "-1,00")]))]
    assert preview_import(session, files).gaps == []


def test_possible_duplicate_when_bank_changed_text(session: Session) -> None:
    day = date(2026, 5, 4)
    commit_import(session, [ImportFile("alt.csv", export([Row(day, "-20,00", "Tankstelle", "A")]))])
    changed = [
        ImportFile("neu.csv", export([Row(day + timedelta(1), "-20,00", "Tankstelle", "B")]))
    ]

    preview = preview_import(session, changed)
    assert preview.new_count == 1
    [hint] = preview.possible_duplicates
    assert (hint.file_name, hint.existing_booking_date, hint.existing_purpose) == (
        "neu.csv",
        day,
        "A",
    )


def test_possible_duplicate_between_files_of_one_run(session: Session) -> None:
    day = date(2026, 5, 4)
    files = [
        ImportFile("a.csv", export([Row(day, "-20,00", "Tankstelle", "A")])),
        ImportFile("b.csv", export([Row(day, "-20,00", "Tankstelle", "B")])),
    ]
    assert len(preview_import(session, files).possible_duplicates) == 1


def test_same_file_twice_in_one_run(session: Session) -> None:
    data = export([Row(date(2026, 1, 5), "-1,00")])
    preview = preview_import(session, [ImportFile("a.csv", data), ImportFile("a (1).csv", data)])
    assert preview.files[1].duplicate_in_run
    assert (preview.new_count, preview.duplicate_count) == (1, 1)


def test_import_is_atomic(session: Session, monkeypatch: pytest.MonkeyPatch) -> None:
    original = import_service.new_transaction
    calls = 0

    def failing(*args: object) -> Transaction:
        nonlocal calls
        calls += 1
        if calls == 3:
            raise RuntimeError("Simulierter Fehler")
        return original(*args)  # type: ignore[arg-type]

    monkeypatch.setattr(import_service, "new_transaction", failing)
    files = [
        ImportFile(
            "a.csv", export([Row(date(2026, 1, 5), "-1,00"), Row(date(2026, 1, 6), "-2,00")])
        ),
        ImportFile("b.csv", export([Row(date(2026, 1, 7), "-3,00")])),
    ]
    with pytest.raises(RuntimeError):
        commit_import(session, files)

    assert count(session, Account) == 0
    assert count(session, ImportBatch) == 0
    assert count(session, Transaction) == 0
