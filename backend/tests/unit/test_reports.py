from localledger.domain.enums import CategoryKind as K
from localledger.domain.reports import (
    UNCATEGORIZED_NAME,
    AmountSum,
    CategoryInfo,
    build_category_report,
    main_category_id,
)

CATEGORIES = [
    CategoryInfo(1, "Lebenshaltung", None, K.EXPENSE, "#f28e2b", 0),
    CategoryInfo(2, "Lebensmittel", 1, K.EXPENSE, "#f28e2b", 0),
    CategoryInfo(3, "Drogerie", 1, K.EXPENSE, "#f28e2b", 1),
    CategoryInfo(4, "Wohnen", None, K.EXPENSE, "#4e79a7", 1),
    CategoryInfo(5, "Miete", 4, K.EXPENSE, "#4e79a7", 0),
    CategoryInfo(6, "Einnahmen", None, K.INCOME, "#b07aa1", 2),
    CategoryInfo(7, "Gehalt", 6, K.INCOME, "#b07aa1", 0),
    CategoryInfo(8, "Umbuchungen", None, K.TRANSFER, "#9c9c9c", 3),
    # A subcategory whose kind differs from its parent.
    CategoryInfo(9, "Erstattungen", 4, K.INCOME, "#4e79a7", 1),
]


def s(category_id: int | None, total: int, count: int = 1) -> AmountSum:
    return AmountSum(category_id, total, count)


CURRENT = [
    s(2, -12345, 3),
    s(2, 500),  # refund at the supermarket, reduces expenses
    s(3, -1999),
    s(1, -1000),  # booked on the main category directly
    s(5, -125000),
    s(7, 345678),
    s(9, 2000),
    s(8, -50000),
    s(None, -700, 2),
    s(None, 1500),
]


def test_section_totals_are_cent_exact() -> None:
    report = build_category_report(CATEGORIES, CURRENT, [], [])

    assert report.expense_totals.current == -12345 + 500 - 1999 - 1000 - 125000 - 700
    assert report.income_totals.current == 345678 + 2000 + 1500
    assert report.balance_cents == 345678 + 2000 + 1500 - 12345 + 500 - 1999 - 1000 - 125000 - 700
    assert report.transfers == []
    assert report.transfer_totals.current == 0


def test_main_categories_aggregate_children_and_direct_bookings() -> None:
    report = build_category_report(CATEGORIES, CURRENT, [], [])
    names = [row.name for row in report.expenses]
    assert names == ["Wohnen", "Lebenshaltung", UNCATEGORIZED_NAME]  # biggest first

    living = report.expenses[1]
    assert living.total_cents == -12345 + 500 - 1999 - 1000
    assert living.count == 6
    assert living.direct_cents == -1000
    assert [(c.name, c.total_cents, c.count) for c in living.children] == [
        ("Lebensmittel", -11845, 4),
        ("Drogerie", -1999, 1),
    ]


def test_uncategorized_is_split_by_sign() -> None:
    report = build_category_report(CATEGORIES, CURRENT, [], [])
    expense_uncat = next(r for r in report.expenses if r.category_id is None)
    income_uncat = next(r for r in report.income if r.category_id is None)
    assert (expense_uncat.total_cents, expense_uncat.count) == (-700, 2)
    assert (income_uncat.total_cents, income_uncat.count) == (1500, 1)


def test_subcategory_with_other_kind_is_shown_in_its_section() -> None:
    report = build_category_report(CATEGORIES, CURRENT, [], [])
    income_names = [row.name for row in report.income]
    assert income_names == ["Einnahmen", "Erstattungen", UNCATEGORIZED_NAME]
    housing = next(r for r in report.expenses if r.name == "Wohnen")
    assert [c.name for c in housing.children] == ["Miete"]


def test_shares_relate_to_section_total() -> None:
    report = build_category_report(CATEGORIES, CURRENT, [], [])
    total = abs(report.expense_totals.current)
    housing = report.expenses[0]
    assert housing.share == round(125000 / total, 4)
    assert round(sum(row.share for row in report.expenses), 2) == 1.0


def test_transfers_can_be_included() -> None:
    report = build_category_report(CATEGORIES, CURRENT, [], [], include_transfers=True)
    assert [(r.name, r.total_cents) for r in report.transfers] == [("Umbuchungen", -50000)]
    assert report.transfer_totals.current == -50000
    hidden = build_category_report(CATEGORIES, CURRENT, [], [])
    assert report.balance_cents == hidden.balance_cents - 50000


def test_comparison_values() -> None:
    previous = [s(2, -10000), s(5, -125000)]
    previous_year = [s(2, -9000), s(3, -300)]
    report = build_category_report(CATEGORIES, CURRENT, previous, previous_year)

    living = next(r for r in report.expenses if r.name == "Lebenshaltung")
    assert (living.previous_cents, living.previous_year_cents) == (-10000, -9300)
    food = living.children[0]
    assert (food.previous_cents, food.previous_year_cents) == (-10000, -9000)
    assert report.expense_totals.previous == -135000
    assert report.expense_totals.previous_year == -9300


def test_category_only_in_previous_period_is_still_listed() -> None:
    report = build_category_report(CATEGORIES, [s(5, -1000)], [s(3, -200)], [])
    living = next(r for r in report.expenses if r.name == "Lebenshaltung")
    assert (living.total_cents, living.count, living.previous_cents) == (0, 0, -200)
    assert [c.name for c in living.children] == ["Drogerie"]


def test_empty_report() -> None:
    report = build_category_report(CATEGORIES, [], [], [])
    assert (report.expenses, report.income, report.balance_cents) == ([], [], 0)


def test_main_category_id() -> None:
    by_id = {c.id: c for c in CATEGORIES}
    assert main_category_id(by_id, 2) == 1
    assert main_category_id(by_id, 1) == 1
    assert main_category_id(by_id, None) is None
    assert main_category_id(by_id, 999) is None
