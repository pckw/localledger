from localledger.domain.default_categories import DEFAULT_CATEGORIES
from localledger.domain.enums import CategoryKind


def test_main_category_names_are_unique() -> None:
    names = [template.name for template in DEFAULT_CATEGORIES]
    assert len(names) == len(set(names))


def test_kinds_match_concept() -> None:
    kinds = {template.name: template.kind for template in DEFAULT_CATEGORIES}
    assert kinds["Einnahmen"] is CategoryKind.INCOME
    assert kinds["Umbuchungen"] is CategoryKind.TRANSFER
    assert kinds["Wohnen"] is CategoryKind.EXPENSE
