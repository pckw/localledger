"""Reports per category and month (concept 7.3, AP5)."""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import date

from sqlalchemy.orm import Session

from localledger.db.repositories import reports as repo
from localledger.domain.enums import CategoryKind
from localledger.domain.periods import (
    Period,
    last_months,
    months_in,
    previous_period,
    previous_year,
    whole_months_between,
)
from localledger.domain.reports import (
    CategoryReport,
    build_category_report,
    main_category_id,
    section_of,
)
from localledger.domain.running_costs import RunningCosts, build_running_costs


@dataclass(frozen=True)
class CategoryReportResult:
    period: Period
    previous_period: Period
    previous_year_period: Period
    include_transfers: bool
    report: CategoryReport

    @property
    def income_cents(self) -> int:
        return self.report.income_totals.current

    @property
    def expense_cents(self) -> int:
        """Net expenses of the period (negative)."""
        return self.report.expense_totals.current

    @property
    def balance_cents(self) -> int:
        return self.report.balance_cents


@dataclass
class MonthRow:
    year: int
    month: int
    income_cents: int = 0
    expense_cents: int = 0
    transfer_cents: int = 0
    #: Net expenses per main category (None = uncategorized).
    expenses_by_main_category: dict[int | None, int] = field(default_factory=dict)
    #: Net income per main category (None = uncategorized).
    income_by_main_category: dict[int | None, int] = field(default_factory=dict)
    #: The same sums per category as booked (main or subcategory).
    expenses_by_category: dict[int | None, int] = field(default_factory=dict)
    income_by_category: dict[int | None, int] = field(default_factory=dict)

    @property
    def balance_cents(self) -> int:
        return self.income_cents + self.expense_cents + self.transfer_cents


def category_report(
    session: Session,
    period: Period,
    include_transfers: bool = False,
    account_id: int | None = None,
) -> CategoryReportResult:
    """Totals per category with comparison to the previous period and year."""
    before = previous_period(period)
    year_before = previous_year(period)
    report = build_category_report(
        repo.category_infos(session),
        repo.sums_by_category(session, period, account_id),
        repo.sums_by_category(session, before, account_id),
        repo.sums_by_category(session, year_before, account_id),
        include_transfers=include_transfers,
    )
    return CategoryReportResult(
        period=period,
        previous_period=before,
        previous_year_period=year_before,
        include_transfers=include_transfers,
        report=report,
    )


def monthly_report(
    session: Session,
    period: Period,
    include_transfers: bool = False,
    account_id: int | None = None,
) -> list[MonthRow]:
    """One row per month of the period (also months without transactions)."""
    categories = {info.id: info for info in repo.category_infos(session)}
    rows = {key: MonthRow(*key) for key in months_in(period)}
    for year, month, item in repo.monthly_sums_by_category(session, period, account_id):
        category = categories.get(item.category_id) if item.category_id is not None else None
        section = section_of(category, item.total_cents)
        row = rows[(year, month)]
        main_id = main_category_id(categories, item.category_id)
        if section is CategoryKind.EXPENSE:
            row.expense_cents += item.total_cents
            by_main = row.expenses_by_main_category
            by_category = row.expenses_by_category
        elif section is CategoryKind.INCOME:
            row.income_cents += item.total_cents
            by_main = row.income_by_main_category
            by_category = row.income_by_category
        else:
            if include_transfers:
                row.transfer_cents += item.total_cents
            continue
        by_main[main_id] = by_main.get(main_id, 0) + item.total_cents
        category_id = category.id if category is not None else None
        by_category[category_id] = by_category.get(category_id, 0) + item.total_cents
    return list(rows.values())


@dataclass(frozen=True)
class RunningCostsResult:
    #: Averaged months; ``None`` if there is no complete month yet.
    period: Period | None
    months: int
    #: How many months can be averaged at most.
    available_months: int
    first_booking_date: date | None
    last_booking_date: date | None
    #: Whether any category is marked as running costs.
    has_categories: bool
    costs: RunningCosts


def running_costs_report(
    session: Session, months: int, account_id: int | None = None
) -> RunningCostsResult:
    """Monthly average of the marked categories over the last ``months`` complete months."""
    categories = repo.category_infos(session)
    has_categories = any(category.running_cost for category in categories)
    dates = repo.booking_date_range(session, account_id)
    # The exports may cut off the months of the first and the last transaction,
    # so only the months between them are certainly complete.
    available = whole_months_between(*dates) if dates is not None else None
    first, last = dates if dates is not None else (None, None)
    if available is None:
        return RunningCostsResult(
            None, 0, 0, first, last, has_categories, RunningCosts(0, 0, rows=[])
        )
    period = last_months(available, months)
    month_count = len(months_in(period))
    return RunningCostsResult(
        period=period,
        months=month_count,
        available_months=len(months_in(available)),
        first_booking_date=first,
        last_booking_date=last,
        has_categories=has_categories,
        costs=build_running_costs(
            categories, repo.sums_by_category(session, period, account_id), month_count
        ),
    )


def drilldown_category_ids(session: Session, category_id: int) -> list[int]:
    """The category and its subcategories, for the filtered transaction list."""
    children: dict[int, list[int]] = defaultdict(list)
    for info in repo.category_infos(session):
        if info.parent_id is not None:
            children[info.parent_id].append(info.id)
    return [category_id, *children.get(category_id, [])]
