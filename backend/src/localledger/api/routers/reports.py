from datetime import date
from typing import Annotated

from fastapi import APIRouter, Query

from localledger.api.deps import SessionDep
from localledger.api.schemas.reports import (
    CategoryAmountOut,
    CategoryReportOut,
    MainCategoryAmountOut,
    MonthRowOut,
    PeriodOut,
    ReportRowOut,
    RunningCostRowOut,
    RunningCostsOut,
    SectionTotalsOut,
)
from localledger.domain.periods import Period
from localledger.domain.reports import ReportRow
from localledger.domain.running_costs import RunningCostRow
from localledger.services import report_service
from localledger.services.errors import InvalidRequestError

router = APIRouter(prefix="/reports", tags=["reports"])

FromQuery = Annotated[date, Query(alias="from", description="Erster Tag (inklusive)")]
ToQuery = Annotated[date, Query(description="Letzter Tag (inklusive)")]


def _period(start: date, end: date) -> Period:
    try:
        return Period(start, end)
    except ValueError as exc:
        raise InvalidRequestError(str(exc)) from None


def _row(row: ReportRow) -> ReportRowOut:
    return ReportRowOut(
        category_id=row.category_id,
        name=row.name,
        color=row.color,
        total_cents=row.total_cents,
        count=row.count,
        share=row.share,
        previous_cents=row.previous_cents,
        previous_year_cents=row.previous_year_cents,
        direct_cents=row.direct_cents,
        children=[_row(child) for child in row.children],
    )


def _period_out(period: Period) -> PeriodOut:
    return PeriodOut(start=period.start, end=period.end)


@router.get("/by-category")
def report_by_category(
    session: SessionDep,
    from_: FromQuery,
    to: ToQuery,
    include_transfers: bool = False,
    account_id: int | None = None,
) -> CategoryReportOut:
    """Totals per category with previous period and previous year."""
    result = report_service.category_report(
        session, _period(from_, to), include_transfers=include_transfers, account_id=account_id
    )
    report = result.report
    return CategoryReportOut(
        period=_period_out(result.period),
        previous_period=_period_out(result.previous_period),
        previous_year_period=_period_out(result.previous_year_period),
        include_transfers=result.include_transfers,
        income_cents=result.income_cents,
        expense_cents=result.expense_cents,
        balance_cents=result.balance_cents,
        expenses=[_row(r) for r in report.expenses],
        income=[_row(r) for r in report.income],
        transfers=[_row(r) for r in report.transfers],
        expense_totals=SectionTotalsOut.model_validate(report.expense_totals),
        income_totals=SectionTotalsOut.model_validate(report.income_totals),
        transfer_totals=SectionTotalsOut.model_validate(report.transfer_totals),
    )


@router.get("/monthly")
def report_monthly(
    session: SessionDep,
    from_: FromQuery,
    to: ToQuery,
    include_transfers: bool = False,
    account_id: int | None = None,
) -> list[MonthRowOut]:
    """One row per month with expenses and income per main category and per category."""
    rows = report_service.monthly_report(
        session, _period(from_, to), include_transfers=include_transfers, account_id=account_id
    )
    return [
        MonthRowOut(
            year=row.year,
            month=row.month,
            income_cents=row.income_cents,
            expense_cents=row.expense_cents,
            transfer_cents=row.transfer_cents,
            balance_cents=row.balance_cents,
            expenses_by_main_category=[
                MainCategoryAmountOut(category_id=k, total_cents=v)
                for k, v in row.expenses_by_main_category.items()
            ],
            income_by_main_category=[
                MainCategoryAmountOut(category_id=k, total_cents=v)
                for k, v in row.income_by_main_category.items()
            ],
            expenses_by_category=[
                CategoryAmountOut(category_id=k, total_cents=v)
                for k, v in row.expenses_by_category.items()
            ],
            income_by_category=[
                CategoryAmountOut(category_id=k, total_cents=v)
                for k, v in row.income_by_category.items()
            ],
        )
        for row in rows
    ]


def _running_cost_row(row: RunningCostRow) -> RunningCostRowOut:
    return RunningCostRowOut(
        category_id=row.category_id,
        name=row.name,
        kind=row.kind,
        color=row.color,
        monthly_cents=row.monthly_cents,
        calculated_cents=row.calculated_cents,
        yearly_cents=row.yearly_cents,
        calculated_year_cents=row.calculated_year_cents,
        manual=row.manual,
        count=row.count,
        partial=row.partial,
        children=[_running_cost_row(child) for child in row.children],
    )


@router.get("/running-costs")
def report_running_costs(
    session: SessionDep,
    months: Annotated[int, Query(ge=1, le=1200, description="Anzahl der letzten Monate")] = 12,
    account_id: int | None = None,
) -> RunningCostsOut:
    """Average monthly costs of the categories marked as running costs.

    The months of the first and the last transaction are never used, because
    they may be incomplete. Manual values replace the averages in all sums.
    """
    result = report_service.running_costs_report(session, months, account_id=account_id)
    return RunningCostsOut(
        period=_period_out(result.period) if result.period is not None else None,
        months=result.months,
        available_months=result.available_months,
        first_booking_date=result.first_booking_date,
        last_booking_date=result.last_booking_date,
        has_categories=result.has_categories,
        monthly_cents=result.costs.monthly_cents,
        yearly_cents=result.costs.yearly_cents,
        rows=[_running_cost_row(row) for row in result.costs.rows],
    )
