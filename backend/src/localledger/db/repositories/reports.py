"""Aggregation queries for reports. Sums are computed in SQL on integer cents."""

from datetime import date

from sqlalchemy import ColumnElement, func, select
from sqlalchemy.orm import Session

from localledger.db.models import Category, Transaction
from localledger.db.repositories.splits import counted
from localledger.domain.periods import Period
from localledger.domain.reports import AmountSum, CategoryInfo


def category_infos(session: Session) -> list[CategoryInfo]:
    return [
        CategoryInfo(
            id=c.id,
            name=c.name,
            parent_id=c.parent_id,
            kind=c.kind,
            color=c.color,
            sort_order=c.sort_order,
            running_cost=c.running_cost,
            running_cost_manual_cents=c.running_cost_manual_cents,
            running_cost_manual_year_cents=c.running_cost_manual_year_cents,
            archived=c.archived,
        )
        for c in session.scalars(select(Category).order_by(Category.sort_order, Category.id))
    ]


def booking_date_range(session: Session, account_id: int | None = None) -> tuple[date, date] | None:
    """Dates of the first and the last transaction, ``None`` without transactions."""
    query = select(func.min(Transaction.booking_date), func.max(Transaction.booking_date))
    if account_id is not None:
        query = query.where(Transaction.account_id == account_id)
    first, last = session.execute(query).one()
    return None if first is None or last is None else (first, last)


def _in_period(period: Period, account_id: int | None) -> list[ColumnElement[bool]]:
    conditions = [
        counted(),
        Transaction.booking_date >= period.start,
        Transaction.booking_date <= period.end,
    ]
    if account_id is not None:
        conditions.append(Transaction.account_id == account_id)
    return conditions


def sums_by_category(
    session: Session, period: Period, account_id: int | None = None
) -> list[AmountSum]:
    """Sums per category; split by sign so uncategorized rows can be sorted by direction."""
    positive = (Transaction.amount_cents > 0).label("positive")
    query = (
        select(
            Transaction.category_id,
            func.sum(Transaction.amount_cents),
            func.count(Transaction.id),
        )
        .where(*_in_period(period, account_id))
        .group_by(Transaction.category_id, positive)
    )
    return [
        AmountSum(category_id, int(total), int(count))
        for category_id, total, count in session.execute(query)
    ]


def monthly_sums_by_category(
    session: Session, period: Period, account_id: int | None = None
) -> list[tuple[int, int, AmountSum]]:
    """(year, month, sum) per month and category, split by sign."""
    positive = (Transaction.amount_cents > 0).label("positive")
    month = func.strftime("%Y-%m", Transaction.booking_date).label("month")
    query = (
        select(
            month,
            Transaction.category_id,
            func.sum(Transaction.amount_cents),
            func.count(Transaction.id),
        )
        .where(*_in_period(period, account_id))
        .group_by(month, Transaction.category_id, positive)
    )
    result: list[tuple[int, int, AmountSum]] = []
    for month_text, category_id, total, count in session.execute(query):
        year, month_number = (int(part) for part in str(month_text).split("-"))
        result.append((year, month_number, AmountSum(category_id, int(total), int(count))))
    return result
