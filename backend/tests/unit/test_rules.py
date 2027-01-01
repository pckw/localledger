import pytest

from localledger.domain.enums import CategorySource, RuleField, RuleOperator
from localledger.domain.rules import (
    CategoryDecision,
    Condition,
    RuleSpec,
    RuleValidationError,
    condition_matches,
    decide_category,
    first_matching_rule,
    rule_matches,
    sort_rules,
    validate_condition,
    validate_conditions,
)
from localledger.domain.rules import TransactionFacts as Facts

F, Op = RuleField, RuleOperator

REWE = Facts(
    counterparty="REWE  Markt GmbH",
    purpose="VISA XXX Hamburg 36,17 EUR",
    booking_text="Lastschrift (Einzugsermächtigung)",
    counterparty_iban=None,
    amount_cents=-3617,
)
SALARY = Facts(
    counterparty="Beispiel Arbeitgeber GmbH",
    purpose="Gehalt Dezember",
    booking_text="Gehalt/Rente",
    counterparty_iban="DE02 1203 0000 0000 2020 51",
    amount_cents=345678,
)


def rule(rule_id: int, category_id: int, *conditions: Condition, priority: int = 100) -> RuleSpec:
    return RuleSpec(rule_id, category_id, priority, True, tuple(conditions))


@pytest.mark.parametrize(
    ("condition", "facts", "expected"),
    [
        (Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"), REWE, True),
        (Condition(F.COUNTERPARTY, Op.CONTAINS, "REWE markt"), REWE, True),  # whitespace collapsed
        (Condition(F.COUNTERPARTY, Op.CONTAINS, "edeka"), REWE, False),
        (Condition(F.COUNTERPARTY, Op.EQUALS, "rewe markt gmbh"), REWE, True),
        (Condition(F.COUNTERPARTY, Op.EQUALS, "rewe"), REWE, False),
        (Condition(F.COUNTERPARTY, Op.STARTS_WITH, "Rewe"), REWE, True),
        (Condition(F.COUNTERPARTY, Op.REGEX, "rewe|edeka"), REWE, True),
        (Condition(F.COUNTERPARTY, Op.REGEX, "^edeka"), REWE, False),
        (Condition(F.PURPOSE, Op.CONTAINS, "hamburg"), REWE, True),
        (Condition(F.BOOKING_TEXT, Op.STARTS_WITH, "lastschrift"), REWE, True),
        (Condition(F.COUNTERPARTY_IBAN, Op.EQUALS, "DE02120300000000202051"), SALARY, True),
        (Condition(F.COUNTERPARTY_IBAN, Op.STARTS_WITH, "de02 1203"), SALARY, True),
        (Condition(F.COUNTERPARTY_IBAN, Op.CONTAINS, "DE"), REWE, False),  # no IBAN
        (Condition(F.AMOUNT, Op.EQUALS, "3617"), REWE, True),  # absolute amount
        (Condition(F.AMOUNT, Op.BETWEEN, "3000:4000"), REWE, True),
        (Condition(F.AMOUNT, Op.BETWEEN, "3617:3617"), REWE, True),  # inclusive
        (Condition(F.AMOUNT, Op.BETWEEN, ":3616"), REWE, False),
        (Condition(F.AMOUNT, Op.BETWEEN, "100000:"), SALARY, True),
        (Condition(F.DIRECTION, Op.IS, "expense"), REWE, True),
        (Condition(F.DIRECTION, Op.IS, "income"), REWE, False),
        (Condition(F.DIRECTION, Op.IS, "income"), SALARY, True),
    ],
)
def test_condition_matches(condition: Condition, facts: Facts, expected: bool) -> None:
    assert condition_matches(condition, facts) is expected


@pytest.mark.parametrize(
    "condition",
    [
        Condition(F.COUNTERPARTY, Op.BETWEEN, "1:2"),
        Condition(F.COUNTERPARTY, Op.IS, "x"),
        Condition(F.AMOUNT, Op.CONTAINS, "1"),
        Condition(F.DIRECTION, Op.EQUALS, "expense"),
        Condition(F.DIRECTION, Op.IS, "ausgabe"),
        Condition(F.COUNTERPARTY, Op.CONTAINS, "  "),
        Condition(F.PURPOSE, Op.REGEX, "([unclosed"),
        Condition(F.AMOUNT, Op.BETWEEN, "10"),
        Condition(F.AMOUNT, Op.BETWEEN, ":"),
        Condition(F.AMOUNT, Op.BETWEEN, "50:10"),
        Condition(F.AMOUNT, Op.BETWEEN, "a:b"),
        Condition(F.AMOUNT, Op.EQUALS, "12,50"),
    ],
)
def test_invalid_conditions_are_rejected_and_never_match(condition: Condition) -> None:
    with pytest.raises(RuleValidationError):
        validate_condition(condition)
    assert condition_matches(condition, REWE) is False


def test_rule_needs_conditions() -> None:
    with pytest.raises(RuleValidationError):
        validate_conditions([])
    assert not rule_matches(rule(1, 10), REWE)


def test_conditions_are_and_combined() -> None:
    netflix = rule(
        1,
        10,
        Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"),
        Condition(F.DIRECTION, Op.IS, "income"),
    )
    assert not rule_matches(netflix, REWE)


def test_inactive_rule_never_matches() -> None:
    inactive = RuleSpec(1, 10, 1, False, (Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"),))
    assert not rule_matches(inactive, REWE)


def test_lowest_priority_wins_then_lowest_id() -> None:
    generic = rule(1, 10, Condition(F.DIRECTION, Op.IS, "expense"), priority=50)
    specific = rule(2, 20, Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"), priority=10)
    same_prio_later = rule(3, 30, Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"), priority=10)

    rules = sort_rules([generic, same_prio_later, specific])
    match = first_matching_rule(REWE, rules)
    assert match is not None
    assert match.id == 2


def test_decision_rule_before_none() -> None:
    rules = sort_rules([rule(7, 20, Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"))])

    assert decide_category(CategorySource.NONE, REWE, rules) == CategoryDecision(
        20, CategorySource.RULE, 7
    )
    assert decide_category(CategorySource.NONE, REWE, []) == CategoryDecision(
        None, CategorySource.NONE
    )


def test_kept_category_stays_unless_a_rule_matches() -> None:
    rules = sort_rules([rule(7, 20, Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"))])

    assert decide_category(CategorySource.KEPT, REWE, []) is None
    assert decide_category(CategorySource.KEPT, REWE, rules) == CategoryDecision(
        20, CategorySource.RULE, 7
    )


@pytest.mark.parametrize("source", list(CategorySource))
def test_manual_is_never_overwritten(source: CategorySource) -> None:
    rules = [rule(1, 20, Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"), priority=0)]
    decision = decide_category(source, REWE, rules)
    if source is CategorySource.MANUAL:
        assert decision is None
    else:
        assert decision is not None
        assert decision.source is CategorySource.RULE


def test_earlier_rule_result_is_replaced_when_rules_change() -> None:
    # A transaction categorized by a rule is re-evaluated (not manual).
    decision = decide_category(CategorySource.RULE, REWE, [])
    assert decision == CategoryDecision(None, CategorySource.NONE)
