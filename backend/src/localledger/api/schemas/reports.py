from datetime import date

from localledger.api.schemas.common import ApiModel
from localledger.domain.enums import CategoryKind


class PeriodOut(ApiModel):
    start: date
    end: date


class ReportRowOut(ApiModel):
    category_id: int | None
    name: str
    color: str | None
    total_cents: int
    count: int
    share: float
    previous_cents: int
    previous_year_cents: int
    direct_cents: int
    children: list["ReportRowOut"]


class SectionTotalsOut(ApiModel):
    current: int
    previous: int
    previous_year: int


class CategoryReportOut(ApiModel):
    period: PeriodOut
    previous_period: PeriodOut
    previous_year_period: PeriodOut
    include_transfers: bool
    income_cents: int
    expense_cents: int
    balance_cents: int
    expenses: list[ReportRowOut]
    income: list[ReportRowOut]
    transfers: list[ReportRowOut]
    expense_totals: SectionTotalsOut
    income_totals: SectionTotalsOut
    transfer_totals: SectionTotalsOut


class MainCategoryAmountOut(ApiModel):
    #: None = uncategorized.
    category_id: int | None
    total_cents: int


class CategoryAmountOut(ApiModel):
    #: Main or subcategory as booked; None = uncategorized.
    category_id: int | None
    total_cents: int


class MonthRowOut(ApiModel):
    year: int
    month: int
    income_cents: int
    expense_cents: int
    transfer_cents: int
    balance_cents: int
    expenses_by_main_category: list[MainCategoryAmountOut]
    income_by_main_category: list[MainCategoryAmountOut]
    expenses_by_category: list[CategoryAmountOut]
    income_by_category: list[CategoryAmountOut]


class RunningCostRowOut(ApiModel):
    category_id: int
    name: str
    kind: CategoryKind
    color: str | None
    #: The value that counts: the manual one if set, else the calculated one.
    monthly_cents: int
    calculated_cents: int
    #: The same per year.
    yearly_cents: int
    calculated_year_cents: int
    #: Whether the user set the values per month and year.
    manual: bool
    count: int
    #: Main category with transactions in the period that are not counted.
    partial: bool
    children: list["RunningCostRowOut"]


class RunningCostsOut(ApiModel):
    #: None if there is no complete month yet.
    period: PeriodOut | None
    #: Averaged months; fewer than requested if not enough are available.
    months: int
    available_months: int
    first_booking_date: date | None
    last_booking_date: date | None
    has_categories: bool
    monthly_cents: int
    yearly_cents: int
    rows: list[RunningCostRowOut]
