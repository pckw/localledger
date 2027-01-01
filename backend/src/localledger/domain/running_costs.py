"""Average monthly running costs per category (concept 7.3).

Only categories the user marked as running costs count, each for the
transactions booked on it directly. The kind of a category does not matter:
a marked income category (e.g. refunds) reduces the costs.

The user can replace the calculated values of a category. Manual values of a
main category stand for all of it, including its subcategories.

Calculated yearly values are twelve times the rounded monthly average.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from localledger.domain.enums import CategoryKind
from localledger.domain.reports import Amount, AmountSum, CategoryInfo, main_category_id

MONTHS_PER_YEAR = 12


@dataclass
class RunningCostRow:
    category_id: int
    name: str
    kind: CategoryKind
    color: str | None
    #: The value that counts: the manual one if set, else the calculated one.
    monthly_cents: int
    #: Average of the transactions; for a main category with the manual values
    #: of its subcategories.
    calculated_cents: int
    #: The same per year.
    yearly_cents: int
    calculated_year_cents: int
    #: Whether the user set the values per month and year.
    manual: bool
    count: int
    #: Main category with transactions in the period that are not counted.
    partial: bool = False
    children: list["RunningCostRow"] = field(default_factory=list)


@dataclass
class RunningCosts:
    monthly_cents: int
    yearly_cents: int
    rows: list[RunningCostRow]


def average_cents(total_cents: int, months: int) -> int:
    """Average per month in whole cents, half cents rounded away from zero."""
    quotient = (2 * abs(total_cents) + months) // (2 * months)
    return quotient if total_cents >= 0 else -quotient


def yearly_from_monthly(monthly_cents: int) -> int:
    return monthly_cents * MONTHS_PER_YEAR


def monthly_from_yearly(yearly_cents: int) -> int:
    return average_cents(yearly_cents, MONTHS_PER_YEAR)


@dataclass(frozen=True)
class _Value:
    """A value per month and year. Sums add up rounded values, as they are shown."""

    month: int = 0
    year: int = 0

    def __add__(self, other: "_Value") -> "_Value":
        return _Value(self.month + other.month, self.year + other.year)


def build_running_costs(
    categories: Sequence[CategoryInfo], sums: Iterable[AmountSum], months: int
) -> RunningCosts:
    """Monthly values per main category with the counted subcategories below.

    Counted categories are listed even without transactions in the period, so
    that manual values stay visible; archived ones only if they have either.
    """
    by_id: Mapping[int, CategoryInfo] = {category.id: category for category in categories}
    counted: dict[int, Amount] = defaultdict(Amount)
    uncounted_mains: set[int] = set()
    for item in sums:
        main_id = main_category_id(by_id, item.category_id)
        if item.category_id is None or main_id is None:
            continue  # uncategorized
        if by_id[item.category_id].running_cost:
            counted[item.category_id] += Amount(item.total_cents, item.count)
        else:
            uncounted_mains.add(main_id)

    listed_by_main: dict[int, list[CategoryInfo]] = defaultdict(list)
    for category in categories:
        has_value = category.id in counted or category.running_cost_manual_cents is not None
        if category.running_cost and (has_value or not category.archived):
            main_id = main_category_id(by_id, category.id)
            assert main_id is not None
            listed_by_main[main_id].append(category)

    def average(amount: Amount) -> _Value:
        month = average_cents(amount.total_cents, months)
        return _Value(month, yearly_from_monthly(month))

    def row(
        category: CategoryInfo, calculated: _Value, count: int
    ) -> tuple[RunningCostRow, _Value]:
        """The row and what it adds to the sum above it."""
        month, year = category.running_cost_manual_cents, category.running_cost_manual_year_cents
        manual = None if month is None or year is None else _Value(month, year)
        value = calculated if manual is None else manual
        result = RunningCostRow(
            category_id=category.id,
            name=category.name,
            kind=category.kind,
            color=category.color,
            monthly_cents=value.month,
            calculated_cents=calculated.month,
            yearly_cents=value.year,
            calculated_year_cents=calculated.year,
            manual=manual is not None,
            count=count,
        )
        return result, value

    def sort_key(item: RunningCostRow) -> tuple[int, int, str]:
        # Highest costs first; net income (positive) last.
        return item.monthly_cents, by_id[item.category_id].sort_order, item.name

    rows: list[RunningCostRow] = []
    total = _Value()
    for main_id, listed in listed_by_main.items():
        direct = counted.get(main_id, Amount())
        value, count = average(direct), direct.count
        children: list[RunningCostRow] = []
        for category in listed:
            if category.id == main_id:
                continue
            amount = counted.get(category.id, Amount())
            child, child_value = row(category, average(amount), amount.count)
            children.append(child)
            value += child_value
            count += amount.count
        main, main_value = row(by_id[main_id], value, count)
        main.partial = main_id in uncounted_mains
        main.children = sorted(children, key=sort_key)
        rows.append(main)
        total += main_value
    rows.sort(key=sort_key)
    return RunningCosts(total.month, total.year, rows)
