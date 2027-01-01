"""Building category reports from aggregated sums (concept 7.3).

Every transaction belongs to exactly one section, given by the kind of its
category (expense, income, transfer). Uncategorized transactions go to
"expense" if negative and "income" if positive. Section totals are net sums:
a refund booked on an expense category reduces that category's expenses.
"""

from collections import defaultdict
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field

from localledger.domain.enums import CategoryKind

UNCATEGORIZED_NAME = "Unkategorisiert"


@dataclass(frozen=True)
class CategoryInfo:
    id: int
    name: str
    parent_id: int | None
    kind: CategoryKind
    color: str | None
    sort_order: int
    running_cost: bool = False
    #: Replace the calculated running costs per month and year; both or none are set.
    running_cost_manual_cents: int | None = None
    running_cost_manual_year_cents: int | None = None
    archived: bool = False


@dataclass(frozen=True)
class AmountSum:
    """Aggregate of transactions with the same category (and sign if uncategorized)."""

    category_id: int | None
    total_cents: int
    count: int


@dataclass(frozen=True)
class Amount:
    total_cents: int = 0
    count: int = 0

    def __add__(self, other: "Amount") -> "Amount":
        return Amount(self.total_cents + other.total_cents, self.count + other.count)


@dataclass
class ReportRow:
    category_id: int | None
    name: str
    color: str | None
    total_cents: int
    count: int
    #: Share of the section total (0..1), by absolute values.
    share: float
    #: Part booked on the main category itself (not on a subcategory).
    direct_cents: int = 0
    children: list["ReportRow"] = field(default_factory=list)


@dataclass
class CategoryReport:
    expenses: list[ReportRow]
    income: list[ReportRow]
    #: Only filled when transfers are included.
    transfers: list[ReportRow]
    #: Net sums of the sections.
    expense_cents: int
    income_cents: int
    transfer_cents: int

    @property
    def balance_cents(self) -> int:
        """Net result of the period (transfers count only when included)."""
        return self.income_cents + self.expense_cents + self.transfer_cents


# Key of an amount bucket: (section, category id or None for uncategorized).
_Key = tuple[CategoryKind, int | None]


def section_of(category: CategoryInfo | None, total_cents: int) -> CategoryKind:
    if category is not None:
        return category.kind
    return CategoryKind.INCOME if total_cents > 0 else CategoryKind.EXPENSE


def bucket_sums(
    categories: Mapping[int, CategoryInfo], sums: Iterable[AmountSum]
) -> dict[_Key, Amount]:
    """Sort sums into (section, category) buckets."""
    buckets: dict[_Key, Amount] = defaultdict(Amount)
    for item in sums:
        category = categories.get(item.category_id) if item.category_id is not None else None
        category_id = category.id if category is not None else None
        key = (section_of(category, item.total_cents), category_id)
        buckets[key] = buckets[key] + Amount(item.total_cents, item.count)
    return dict(buckets)


def _sort_key(row: ReportRow, sort_orders: Mapping[int | None, int]) -> tuple[int, int, str]:
    # Biggest absolute amount first; uncategorized last among equals.
    return (-abs(row.total_cents), sort_orders.get(row.category_id, 10**6), row.name)


def _share(part: int, whole: int) -> float:
    return round(abs(part) / abs(whole), 4) if whole else 0.0


def build_section(
    section: CategoryKind,
    categories: Mapping[int, CategoryInfo],
    amounts: Mapping[_Key, Amount],
) -> tuple[list[ReportRow], int]:
    """Rows of one section (main categories with their subcategories) and its total."""
    section_cents = sum(a.total_cents for (s, _), a in amounts.items() if s is section)
    children_of: dict[int, list[CategoryInfo]] = defaultdict(list)
    for category in categories.values():
        if category.parent_id is not None and category.parent_id in categories:
            children_of[category.parent_id].append(category)
    sort_orders: dict[int | None, int] = {c.id: c.sort_order for c in categories.values()}

    def leaf_row(category_id: int | None, name: str, color: str | None) -> ReportRow:
        amount = amounts.get((section, category_id), Amount())
        return ReportRow(
            category_id=category_id,
            name=name,
            color=color,
            total_cents=amount.total_cents,
            count=amount.count,
            share=_share(amount.total_cents, section_cents),
            direct_cents=amount.total_cents,
        )

    rows: list[ReportRow] = []
    for category in categories.values():
        parent = categories.get(category.parent_id) if category.parent_id is not None else None
        if parent is not None and parent.kind is category.kind:
            continue  # shown as a child of its parent
        if category.kind is not section:
            continue
        row = leaf_row(category.id, category.name, category.color)
        children = [
            leaf_row(child.id, child.name, child.color)
            for child in children_of.get(category.id, [])
            if child.kind is section
        ]
        row.children = sorted(
            (child for child in children if child.count),
            key=lambda r: _sort_key(r, sort_orders),
        )
        for child in row.children:
            row.total_cents += child.total_cents
            row.count += child.count
        row.share = _share(row.total_cents, section_cents)
        if row.count:
            rows.append(row)

    if section is not CategoryKind.TRANSFER:
        uncategorized = leaf_row(None, UNCATEGORIZED_NAME, None)
        if uncategorized.count:
            rows.append(uncategorized)

    rows.sort(key=lambda r: _sort_key(r, sort_orders))
    return rows, section_cents


def build_category_report(
    categories: Sequence[CategoryInfo],
    sums: Iterable[AmountSum],
    include_transfers: bool = False,
) -> CategoryReport:
    by_id = {category.id: category for category in categories}
    amounts = bucket_sums(by_id, sums)
    expenses, expense_cents = build_section(CategoryKind.EXPENSE, by_id, amounts)
    income, income_cents = build_section(CategoryKind.INCOME, by_id, amounts)
    if include_transfers:
        transfers, transfer_cents = build_section(CategoryKind.TRANSFER, by_id, amounts)
    else:
        transfers, transfer_cents = [], 0
    return CategoryReport(
        expenses=expenses,
        income=income,
        transfers=transfers,
        expense_cents=expense_cents,
        income_cents=income_cents,
        transfer_cents=transfer_cents,
    )


def main_category_id(categories: Mapping[int, CategoryInfo], category_id: int | None) -> int | None:
    """The top-level category of ``category_id`` (two levels)."""
    if category_id is None or category_id not in categories:
        return None
    parent_id = categories[category_id].parent_id
    return parent_id if parent_id is not None and parent_id in categories else category_id
