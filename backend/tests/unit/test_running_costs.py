from dataclasses import replace

import pytest

from localledger.domain.enums import CategoryKind
from localledger.domain.reports import AmountSum, CategoryInfo
from localledger.domain.running_costs import (
    average_cents,
    build_running_costs,
    monthly_from_yearly,
    yearly_from_monthly,
)

EXPENSE, INCOME = CategoryKind.EXPENSE, CategoryKind.INCOME

CATEGORIES = [
    CategoryInfo(1, "Wohnen", None, EXPENSE, None, 0, running_cost=True),
    CategoryInfo(2, "Miete", 1, EXPENSE, None, 0, running_cost=True),
    CategoryInfo(3, "Renovierung", 1, EXPENSE, None, 1, running_cost=False),
    CategoryInfo(4, "Freizeit", None, EXPENSE, None, 1, running_cost=False),
    CategoryInfo(5, "Abos", 4, EXPENSE, None, 0, running_cost=True),
    CategoryInfo(6, "Erstattungen", None, INCOME, None, 2, running_cost=True),
]


@pytest.mark.parametrize(
    ("total", "months", "expected"),
    [(-100, 3, -33), (-200, 3, -67), (-5, 2, -3), (5, 2, 3), (0, 7, 0), (-1200, 12, -100)],
)
def test_average_is_rounded_to_whole_cents(total: int, months: int, expected: int) -> None:
    assert average_cents(total, months) == expected


def test_only_marked_categories_count() -> None:
    costs = build_running_costs(
        CATEGORIES,
        [
            AmountSum(1, -3000, 1),
            AmountSum(2, -90000, 3),
            AmountSum(3, -50000, 1),
            AmountSum(5, -3000, 3),
            AmountSum(5, 300, 1),  # refund, a separate sum by sign
            AmountSum(6, 1500, 1),
            AmountSum(None, -9999, 1),
        ],
        months=3,
    )

    assert [(r.name, r.monthly_cents, r.count, r.partial) for r in costs.rows] == [
        ("Wohnen", -31000, 4, True),
        ("Freizeit", -900, 4, False),
        ("Erstattungen", 500, 1, False),
    ]
    assert [[c.name for c in r.children] for r in costs.rows] == [["Miete"], ["Abos"], []]
    assert costs.monthly_cents == -31400


def test_nothing_marked() -> None:
    categories = [replace(category, running_cost=False) for category in CATEGORIES]
    costs = build_running_costs(categories, [AmountSum(3, -100, 1)], months=1)
    assert (costs.rows, costs.monthly_cents, costs.yearly_cents) == ([], 0, 0)


def with_manual(values: dict[int, int]) -> list[CategoryInfo]:
    return [
        replace(
            c,
            running_cost_manual_cents=values[c.id],
            running_cost_manual_year_cents=yearly_from_monthly(values[c.id]),
        )
        if c.id in values
        else c
        for c in CATEGORIES
    ]


SUMS = [AmountSum(1, -3000, 1), AmountSum(2, -90000, 3), AmountSum(5, -3000, 3)]


def test_manual_value_of_a_subcategory_counts_in_all_sums() -> None:
    costs = build_running_costs(with_manual({2: -50000}), SUMS, months=3)

    housing = costs.rows[0]
    rent = housing.children[0]
    assert (rent.monthly_cents, rent.calculated_cents, rent.manual) == (-50000, -30000, True)
    assert (rent.yearly_cents, rent.calculated_year_cents) == (-600000, -360000)
    assert (housing.monthly_cents, housing.yearly_cents, housing.manual) == (
        -51000,
        -612000,
        False,
    )
    assert housing.count == 4  # transactions stay as they are
    assert costs.monthly_cents == -52000


def test_manual_value_of_a_main_category_replaces_its_subcategories() -> None:
    costs = build_running_costs(with_manual({1: -40000, 2: -50000}), SUMS, months=3)

    housing = costs.rows[0]
    # Without its own manual value, the one of "Miete" would count again.
    assert (housing.monthly_cents, housing.calculated_cents) == (-40000, -51000)
    assert housing.children[0].monthly_cents == -50000
    assert costs.monthly_cents == -41000


def test_manual_zero_is_a_value() -> None:
    costs = build_running_costs(with_manual({1: 0}), SUMS, months=3)
    assert costs.monthly_cents == -1000


def test_counted_categories_are_listed_without_transactions() -> None:
    categories = [replace(c, archived=c.id in (5, 6)) for c in with_manual({5: -999})]
    costs = build_running_costs(categories, [], months=3)
    # "Erstattungen" is archived and has no value at all.
    assert [(r.name, r.monthly_cents) for r in costs.rows] == [("Freizeit", -999), ("Wohnen", 0)]
    assert costs.monthly_cents == -999


def test_totals_add_up_the_shown_values() -> None:
    sums = [AmountSum(2, -100, 1), AmountSum(5, -100, 1), AmountSum(6, -100, 1)]
    costs = build_running_costs(CATEGORIES, sums, months=3)
    assert [r.monthly_cents for r in costs.rows] == [-33, -33, -33]
    assert costs.monthly_cents == -99
    # Twelve times the monthly value as shown.
    assert [r.yearly_cents for r in costs.rows] == [-396, -396, -396]
    assert costs.yearly_cents == -1188


def test_manual_yearly_value_is_kept_exactly() -> None:
    month = monthly_from_yearly(-100000)
    assert month == -8333
    categories = [
        replace(c, running_cost_manual_cents=month, running_cost_manual_year_cents=-100000)
        if c.id == 2
        else c
        for c in CATEGORIES
    ]
    costs = build_running_costs(categories, SUMS, months=3)
    housing = costs.rows[0]
    assert (housing.children[0].monthly_cents, housing.children[0].yearly_cents) == (month, -100000)
    assert (housing.monthly_cents, housing.yearly_cents) == (month - 1000, -112000)
    assert (costs.monthly_cents, costs.yearly_cents) == (month - 2000, -124000)
