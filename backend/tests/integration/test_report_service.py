from datetime import UTC, date, datetime

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from localledger.db.models import Account, Category, ImportBatch, Transaction
from localledger.domain.enums import CategorySource
from localledger.domain.periods import Period, month_period, quarter_period
from localledger.domain.reports import UNCATEGORIZED_NAME
from localledger.services.category_service import create_category, update_category
from localledger.services.report_service import (
    category_report,
    drilldown_category_ids,
    monthly_report,
    running_costs_report,
)


class Book:
    """Insert transactions with fixed categories (seeded starter categories)."""

    def __init__(self, session: Session) -> None:
        self.session = session
        self.account = Account(account_number="1", name="Giro", import_format="test")
        self.batch = ImportBatch(
            account=self.account,
            file_name="test.csv",
            file_sha256="0" * 64,
            imported_at=datetime.now(UTC).replace(tzinfo=None),
        )
        session.add_all([self.account, self.batch])
        self.counter = 0

    def category(self, name: str) -> int:
        return self.session.scalars(select(Category.id).where(Category.name == name)).one()

    def add(self, day: date, cents: int, category: str | None = None) -> None:
        self.counter += 1
        self.session.add(
            Transaction(
                account=self.account,
                import_batch=self.batch,
                booking_date=day,
                amount_cents=cents,
                fingerprint=f"{self.counter:064d}",
                occurrence=1,
                category_id=self.category(category) if category else None,
                category_source=CategorySource.MANUAL if category else CategorySource.NONE,
                raw={},
            )
        )

    def flush(self) -> None:
        self.session.flush()


@pytest.fixture
def book(session: Session) -> Book:
    b = Book(session)
    # December 2026
    b.add(date(2026, 12, 1), 345678, "Gehalt")
    b.add(date(2026, 12, 1), -125000, "Miete")
    b.add(date(2026, 12, 3), -3617, "Lebensmittel")
    b.add(date(2026, 12, 10), -8243, "Lebensmittel")
    b.add(date(2026, 12, 11), 499, "Lebensmittel")  # refund
    b.add(date(2026, 12, 15), -1299, "Abos & Streaming")
    b.add(date(2026, 12, 20), -50000, "Umbuchungen")
    b.add(date(2026, 12, 24), -1, None)
    b.add(date(2026, 12, 31), 899, None)
    # November 2026 (previous period)
    b.add(date(2026, 11, 1), 345678, "Gehalt")
    b.add(date(2026, 11, 1), -125000, "Miete")
    b.add(date(2026, 11, 5), -10001, "Lebensmittel")
    # December 2025 (previous year)
    b.add(date(2025, 12, 2), -9999, "Lebensmittel")
    b.add(date(2025, 12, 2), 300000, "Gehalt")
    b.flush()
    return b


def test_category_report_for_a_month(session: Session, book: Book) -> None:
    result = category_report(session, month_period(2026, 12))

    assert result.income_cents == 345678 + 899
    assert result.expense_cents == -125000 - 3617 - 8243 + 499 - 1299 - 1
    assert result.balance_cents == 345678 + 899 - 125000 - 3617 - 8243 + 499 - 1299 - 1
    assert result.previous_period == month_period(2026, 11)
    assert result.previous_year_period == month_period(2025, 12)

    report = result.report
    assert [r.name for r in report.expenses] == [
        "Wohnen",
        "Lebenshaltung",
        "Freizeit",
        UNCATEGORIZED_NAME,
    ]
    living = report.expenses[1]
    assert living.total_cents == -3617 - 8243 + 499
    assert living.previous_cents == -10001
    assert living.previous_year_cents == -9999
    assert [(c.name, c.count) for c in living.children] == [("Lebensmittel", 3)]
    assert report.income_totals.previous == 345678
    assert report.income_totals.previous_year == 300000
    assert report.transfers == []


def test_transfers_are_hidden_by_default_and_can_be_included(session: Session, book: Book) -> None:
    hidden = category_report(session, month_period(2026, 12))
    shown = category_report(session, month_period(2026, 12), include_transfers=True)
    assert [r.name for r in shown.report.transfers] == ["Umbuchungen"]
    assert shown.balance_cents == hidden.balance_cents - 50000
    assert shown.expense_cents == hidden.expense_cents  # transfers are no expenses


def test_quarter_report_sums_all_months(session: Session, book: Book) -> None:
    result = category_report(session, quarter_period(2026, 4))
    assert result.income_cents == 345678 * 2 + 899
    assert result.previous_period == quarter_period(2026, 3)


def test_monthly_report(session: Session, book: Book) -> None:
    rows = monthly_report(session, Period(date(2026, 10, 1), date(2026, 12, 31)))

    assert [(r.year, r.month) for r in rows] == [(2026, 10), (2026, 11), (2026, 12)]
    october, november, december = rows
    assert (october.income_cents, october.expense_cents, october.balance_cents) == (0, 0, 0)
    assert november.expense_cents == -135001
    assert december.income_cents == 345678 + 899
    assert december.expense_cents == -125000 - 3617 - 8243 + 499 - 1299 - 1
    assert december.transfer_cents == 0

    housing = book.category("Wohnen")
    living = book.category("Lebenshaltung")
    assert december.expenses_by_main_category == {
        housing: -125000,
        living: -11361,
        book.category("Freizeit"): -1299,
        None: -1,
    }
    assert december.income_by_main_category == {book.category("Einnahmen"): 345678, None: 899}
    # The same sums, split by the category as booked.
    assert december.expenses_by_category[book.category("Miete")] == -125000
    assert housing not in december.expenses_by_category
    assert sum(december.expenses_by_category.values()) == december.expense_cents
    assert sum(december.income_by_category.values()) == december.income_cents


def test_monthly_report_with_transfers(session: Session, book: Book) -> None:
    [december] = monthly_report(session, month_period(2026, 12), include_transfers=True)
    assert december.transfer_cents == -50000


def test_drilldown_includes_subcategories(session: Session, book: Book) -> None:
    living = book.category("Lebenshaltung")
    ids = drilldown_category_ids(session, living)
    assert ids[0] == living
    assert set(ids[1:]) == {
        book.category("Lebensmittel"),
        book.category("Drogerie"),
        book.category("Kleidung"),
    }
    assert drilldown_category_ids(session, book.category("Miete")) == [book.category("Miete")]


@pytest.fixture
def running(session: Session) -> Book:
    """Bookings from August 15th to December 3rd; "Wohnen" and "Abos" are running costs."""
    b = Book(session)
    b.add(date(2026, 8, 15), -99999, "Miete")  # first month: never used
    b.add(date(2026, 9, 1), -80000, "Miete")
    b.add(date(2026, 9, 30), -2000, "Abos & Streaming")
    # October has no transactions at all but still counts as a month.
    b.add(date(2026, 11, 1), -100000, "Miete")
    b.add(date(2026, 11, 30), -1000, "Abos & Streaming")
    b.add(date(2026, 11, 30), -7777, "Ausgehen")
    b.add(date(2026, 12, 3), -99999, "Miete")  # last month: never used
    b.flush()
    update_category(session, b.category("Wohnen"), running_cost=True)
    update_category(session, b.category("Abos & Streaming"), running_cost=True)
    return b


def test_running_costs_leave_out_first_and_last_month(session: Session, running: Book) -> None:
    result = running_costs_report(session, months=12)

    assert result.period == Period(date(2026, 9, 1), date(2026, 11, 30))
    assert (result.months, result.available_months) == (3, 3)
    assert (result.first_booking_date, result.last_booking_date) == (
        date(2026, 8, 15),
        date(2026, 12, 3),
    )
    assert [(r.name, r.monthly_cents, r.partial) for r in result.costs.rows] == [
        ("Wohnen", -60000, False),
        ("Freizeit", -1000, True),
    ]
    assert result.costs.monthly_cents == -61000


def test_running_costs_average_the_last_months(session: Session, running: Book) -> None:
    one = running_costs_report(session, months=1)
    assert one.period == month_period(2026, 11)
    assert one.costs.monthly_cents == -101000
    two = running_costs_report(session, months=2)
    assert two.period == Period(date(2026, 10, 1), date(2026, 11, 30))
    assert two.costs.monthly_cents == -50500


def test_running_costs_without_a_complete_month(session: Session) -> None:
    empty = running_costs_report(session, months=12)
    assert (empty.period, empty.months, empty.first_booking_date) == (None, 0, None)

    b = Book(session)
    b.add(date(2026, 11, 1), -100, "Miete")
    b.add(date(2026, 12, 31), -100, "Miete")
    b.flush()
    result = running_costs_report(session, months=12)
    assert (result.period, result.available_months, result.costs.rows) == (None, 0, [])


def test_running_cost_of_main_category_applies_to_subcategories(session: Session) -> None:
    b = Book(session)
    main = update_category(session, b.category("Wohnen"), running_cost=True)
    assert all(child.running_cost for child in main.children)
    assert create_category(session, "Strom", parent_id=main.id).running_cost

    rent = update_category(session, b.category("Miete"), running_cost=False)
    assert (rent.running_cost, main.running_cost) == (False, True)
    renamed = update_category(session, main.id, name="Zuhause")
    assert renamed.running_cost and not rent.running_cost


def test_manual_running_costs_survive_a_change_of_the_period(
    session: Session, running: Book
) -> None:
    rent = running.category("Miete")
    before = category_report(session, month_period(2026, 11))
    update_category(session, rent, running_cost_manual_cents=-90000)

    assert running_costs_report(session, months=3).costs.monthly_cents == -91000
    assert running_costs_report(session, months=1).costs.monthly_cents == -91000
    # Neither transactions nor other reports change, nor do other edits touch the value.
    assert category_report(session, month_period(2026, 11)) == before
    assert update_category(session, rent, name="Kaltmiete").running_cost_manual_cents == -90000

    update_category(session, rent, running_cost_manual_cents=None)
    assert running_costs_report(session, months=3).costs.monthly_cents == -61000
