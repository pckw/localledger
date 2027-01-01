"""Date range helpers."""

import calendar
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import date, timedelta


def month_key(day: date) -> tuple[int, int]:
    return day.year, day.month


def find_month_gaps(dates: Iterable[date]) -> list[tuple[int, int]]:
    """Months without any date between the first and the last month.

    Used to hint at missing exports after importing several files.
    """
    months = {month_key(day) for day in dates}
    if not months:
        return []
    year, month = min(months)
    last = max(months)
    gaps: list[tuple[int, int]] = []
    while (year, month) < last:
        if (year, month) not in months:
            gaps.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return gaps


@dataclass(frozen=True)
class Period:
    """An inclusive date range."""

    start: date
    end: date

    def __post_init__(self) -> None:
        if self.start > self.end:
            raise ValueError("Zeitraum: Beginn liegt nach dem Ende.")

    @property
    def days(self) -> int:
        return (self.end - self.start).days + 1

    def contains(self, day: date) -> bool:
        return self.start <= day <= self.end


def _last_day_of_month(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def _add_months(day: date, months: int, clamp_to_month_end: bool = False) -> date:
    index = day.year * 12 + (day.month - 1) + months
    year, month = divmod(index, 12)
    month += 1
    last = _last_day_of_month(year, month)
    return date(year, month, last if clamp_to_month_end else min(day.day, last))


def month_period(year: int, month: int) -> Period:
    return Period(date(year, month, 1), date(year, month, _last_day_of_month(year, month)))


def quarter_period(year: int, quarter: int) -> Period:
    if not 1 <= quarter <= 4:
        raise ValueError("Quartal muss zwischen 1 und 4 liegen.")
    first_month = (quarter - 1) * 3 + 1
    return Period(month_period(year, first_month).start, month_period(year, first_month + 2).end)


def year_period(year: int) -> Period:
    return Period(date(year, 1, 1), date(year, 12, 31))


def _whole_months(period: Period) -> int | None:
    """Number of calendar months if the period consists of whole months."""
    if period.start.day != 1:
        return None
    if period.end.day != _last_day_of_month(period.end.year, period.end.month):
        return None
    return (period.end.year - period.start.year) * 12 + period.end.month - period.start.month + 1


def shift_period(period: Period, steps: int) -> Period:
    """Move by whole lengths: months stay months (Feb after Jan), else by days.

    ``steps=-1`` is the previous period, ``steps=1`` the next one.
    """
    months = _whole_months(period)
    if months is not None:
        start = _add_months(period.start, steps * months)
        end = _add_months(start, months - 1, clamp_to_month_end=True)
        return Period(start, end)
    offset = timedelta(days=steps * period.days)
    return Period(period.start + offset, period.end + offset)


def previous_period(period: Period) -> Period:
    return shift_period(period, -1)


def previous_year(period: Period) -> Period:
    """Same period one year earlier (29 Feb becomes 28 Feb)."""
    if _whole_months(period) is not None:
        start = _add_months(period.start, -12)
        end = _add_months(period.end, -12, clamp_to_month_end=True)
        return Period(start, end)
    return Period(_add_months(period.start, -12), _add_months(period.end, -12))


def whole_months_between(first: date, last: date) -> Period | None:
    """The calendar months strictly between the months of two days, if any."""
    start = _add_months(first.replace(day=1), 1)
    end = last.replace(day=1) - timedelta(days=1)
    return Period(start, end) if start <= end else None


def last_months(period: Period, months: int) -> Period:
    """The last ``months`` calendar months of a period of whole months.

    Returns the whole period if it is shorter.
    """
    if months < 1:
        raise ValueError("Es muss mindestens ein Monat ausgewertet werden.")
    start = _add_months(period.end.replace(day=1), 1 - months)
    return Period(max(start, period.start), period.end)


def months_in(period: Period) -> list[tuple[int, int]]:
    """All (year, month) touched by the period, in order."""
    result: list[tuple[int, int]] = []
    year, month = month_key(period.start)
    last = month_key(period.end)
    while (year, month) <= last:
        result.append((year, month))
        year, month = (year + 1, 1) if month == 12 else (year, month + 1)
    return result
