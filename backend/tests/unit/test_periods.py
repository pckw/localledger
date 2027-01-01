from datetime import date

import pytest

from localledger.domain.periods import (
    Period,
    last_months,
    month_period,
    months_in,
    previous_period,
    previous_year,
    quarter_period,
    shift_period,
    whole_months_between,
    year_period,
)


def test_calendar_periods() -> None:
    assert month_period(2024, 2) == Period(date(2024, 2, 1), date(2024, 2, 29))
    assert quarter_period(2026, 4) == Period(date(2026, 10, 1), date(2026, 12, 31))
    assert year_period(2026) == Period(date(2026, 1, 1), date(2026, 12, 31))
    with pytest.raises(ValueError):
        quarter_period(2026, 5)
    with pytest.raises(ValueError):
        Period(date(2026, 2, 1), date(2026, 1, 1))


@pytest.mark.parametrize(
    ("period", "expected"),
    [
        (month_period(2026, 1), month_period(2025, 12)),
        (month_period(2026, 3), month_period(2026, 2)),
        (month_period(2024, 3), month_period(2024, 2)),  # leap year
        (quarter_period(2026, 1), quarter_period(2025, 4)),
        (year_period(2026), year_period(2025)),
        # Free period: same number of days directly before.
        (Period(date(2026, 3, 10), date(2026, 3, 19)), Period(date(2026, 2, 28), date(2026, 3, 9))),
        # Several whole months stay whole months.
        (
            Period(date(2026, 1, 1), date(2026, 2, 28)),
            Period(date(2025, 11, 1), date(2025, 12, 31)),
        ),
    ],
)
def test_previous_period(period: Period, expected: Period) -> None:
    assert previous_period(period) == expected


def test_next_period() -> None:
    assert shift_period(month_period(2026, 12), 1) == month_period(2027, 1)
    assert shift_period(month_period(2026, 1), 1) == month_period(2026, 2)


@pytest.mark.parametrize(
    ("period", "expected"),
    [
        (month_period(2024, 2), month_period(2023, 2)),  # 29 -> 28 days
        (quarter_period(2026, 2), quarter_period(2025, 2)),
        (Period(date(2024, 2, 29), date(2024, 3, 5)), Period(date(2023, 2, 28), date(2023, 3, 5))),
    ],
)
def test_previous_year(period: Period, expected: Period) -> None:
    assert previous_year(period) == expected


def test_months_in() -> None:
    assert months_in(Period(date(2025, 11, 15), date(2026, 2, 1))) == [
        (2025, 11),
        (2025, 12),
        (2026, 1),
        (2026, 2),
    ]


def test_whole_months_between_leaves_out_both_outer_months() -> None:
    between = whole_months_between
    assert between(date(2025, 11, 1), date(2026, 2, 28)) == Period(
        date(2025, 12, 1), date(2026, 1, 31)
    )
    assert between(date(2026, 1, 31), date(2026, 3, 1)) == month_period(2026, 2)
    assert between(date(2026, 1, 1), date(2026, 2, 28)) is None
    assert between(date(2026, 1, 1), date(2026, 1, 31)) is None


def test_last_months() -> None:
    year = year_period(2026)
    assert last_months(year, 1) == month_period(2026, 12)
    assert last_months(year, 3) == quarter_period(2026, 4)
    assert last_months(year, 12) == year
    assert last_months(year, 13) == year
    with pytest.raises(ValueError):
        last_months(year, 0)
