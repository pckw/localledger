from datetime import date

import pytest

from localledger.domain.periods import (
    Period,
    last_months,
    month_period,
    months_in,
    quarter_period,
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
