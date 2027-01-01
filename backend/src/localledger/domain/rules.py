"""Rule engine and category decision (concept chapter 6).

Pure functions without I/O, so they can be tested without a database.

Condition semantics:
- Text fields (counterparty, purpose, booking_text, counterparty_iban) are
  compared on normalized text (lower case, collapsed whitespace; IBANs also
  without spaces) with ``contains``, ``equals``, ``starts_with`` or ``regex``.
- ``amount`` compares the absolute amount in cents: ``equals`` with ``"1250"``
  or ``between`` with ``"min:max"`` (inclusive, either side may be empty).
  Combine with ``direction`` to restrict to expenses or income.
- ``direction`` with ``is`` and ``"expense"`` or ``"income"``.
All conditions of a rule must match (AND). A rule without conditions never
matches. Among matching active rules the lowest priority wins, then the
lowest id.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import lru_cache

from localledger.domain.enums import CategorySource, RuleField, RuleOperator
from localledger.domain.normalize import normalize_text

TEXT_FIELDS = frozenset(
    {
        RuleField.COUNTERPARTY,
        RuleField.PURPOSE,
        RuleField.BOOKING_TEXT,
        RuleField.COUNTERPARTY_IBAN,
    }
)
TEXT_OPERATORS = frozenset(
    {RuleOperator.CONTAINS, RuleOperator.EQUALS, RuleOperator.STARTS_WITH, RuleOperator.REGEX}
)
ALLOWED_OPERATORS: Mapping[RuleField, frozenset[RuleOperator]] = {
    **{field: TEXT_OPERATORS for field in TEXT_FIELDS},
    RuleField.AMOUNT: frozenset({RuleOperator.EQUALS, RuleOperator.BETWEEN}),
    RuleField.DIRECTION: frozenset({RuleOperator.IS}),
}
DIRECTION_EXPENSE = "expense"
DIRECTION_INCOME = "income"


class RuleValidationError(ValueError):
    """A rule or condition is not well-formed."""


@dataclass(frozen=True)
class TransactionFacts:
    """The parts of a transaction rules can look at."""

    counterparty: str | None
    purpose: str | None
    booking_text: str | None
    counterparty_iban: str | None
    amount_cents: int


@dataclass(frozen=True)
class Condition:
    field: RuleField
    operator: RuleOperator
    value: str


@dataclass(frozen=True)
class RuleSpec:
    id: int
    category_id: int
    priority: int
    active: bool
    conditions: tuple[Condition, ...]


@dataclass(frozen=True)
class CategoryDecision:
    category_id: int | None
    source: CategorySource
    rule_id: int | None = None


def _normalize_iban(value: str | None) -> str:
    return normalize_text(value).replace(" ", "")


@lru_cache(maxsize=512)
def _compile(pattern: str) -> re.Pattern[str]:
    return re.compile(pattern, re.IGNORECASE)


def _parse_amount_range(value: str) -> tuple[int | None, int | None]:
    low, separator, high = value.partition(":")
    if not separator:
        raise RuleValidationError(f"Betragsbereich muss 'min:max' sein: {value!r}")
    try:
        bounds = (int(low) if low.strip() else None, int(high) if high.strip() else None)
    except ValueError:
        raise RuleValidationError(f"Ungültiger Betragsbereich: {value!r}") from None
    if bounds == (None, None):
        raise RuleValidationError("Betragsbereich braucht mindestens eine Grenze.")
    if bounds[0] is not None and bounds[1] is not None and bounds[0] > bounds[1]:
        raise RuleValidationError(f"Untergrenze größer als Obergrenze: {value!r}")
    return bounds


def validate_condition(condition: Condition) -> None:
    """Raise ``RuleValidationError`` if the condition cannot be evaluated."""
    allowed = ALLOWED_OPERATORS[condition.field]
    if condition.operator not in allowed:
        raise RuleValidationError(
            f"Operator {condition.operator.value!r} passt nicht zu Feld {condition.field.value!r}."
        )
    value = condition.value
    if condition.field in TEXT_FIELDS:
        if not value.strip():
            raise RuleValidationError("Der Vergleichstext darf nicht leer sein.")
        if condition.operator is RuleOperator.REGEX:
            try:
                _compile(value)
            except re.error as exc:
                raise RuleValidationError(f"Ungültiger regulärer Ausdruck: {exc}") from None
    elif condition.field is RuleField.AMOUNT:
        if condition.operator is RuleOperator.BETWEEN:
            _parse_amount_range(value)
        else:
            try:
                int(value)
            except ValueError:
                raise RuleValidationError(
                    f"Betrag muss in Cent angegeben sein: {value!r}"
                ) from None
    elif value not in (DIRECTION_EXPENSE, DIRECTION_INCOME):
        raise RuleValidationError(f"Richtung muss 'expense' oder 'income' sein: {value!r}")


def validate_conditions(conditions: Sequence[Condition]) -> None:
    if not conditions:
        raise RuleValidationError("Eine Regel braucht mindestens eine Bedingung.")
    for condition in conditions:
        validate_condition(condition)


def _text_of(facts: TransactionFacts, field: RuleField) -> str:
    if field is RuleField.COUNTERPARTY:
        return normalize_text(facts.counterparty)
    if field is RuleField.PURPOSE:
        return normalize_text(facts.purpose)
    if field is RuleField.BOOKING_TEXT:
        return normalize_text(facts.booking_text)
    return _normalize_iban(facts.counterparty_iban)


def condition_matches(condition: Condition, facts: TransactionFacts) -> bool:
    """Evaluate one condition; malformed conditions never match."""
    try:
        validate_condition(condition)
    except RuleValidationError:
        return False

    field, operator = condition.field, condition.operator
    if field in TEXT_FIELDS:
        text = _text_of(facts, field)
        if operator is RuleOperator.REGEX:
            return _compile(condition.value).search(text) is not None
        needle = (
            _normalize_iban(condition.value)
            if field is RuleField.COUNTERPARTY_IBAN
            else normalize_text(condition.value)
        )
        if operator is RuleOperator.CONTAINS:
            return needle in text
        if operator is RuleOperator.EQUALS:
            return text == needle
        return text.startswith(needle)

    if field is RuleField.AMOUNT:
        amount = abs(facts.amount_cents)
        if operator is RuleOperator.EQUALS:
            return amount == abs(int(condition.value))
        low, high = _parse_amount_range(condition.value)
        return (low is None or amount >= low) and (high is None or amount <= high)

    is_expense = facts.amount_cents < 0
    return is_expense if condition.value == DIRECTION_EXPENSE else not is_expense


def rule_matches(rule: RuleSpec, facts: TransactionFacts) -> bool:
    return (
        rule.active
        and bool(rule.conditions)
        and all(condition_matches(c, facts) for c in rule.conditions)
    )


def sort_rules(rules: Iterable[RuleSpec]) -> list[RuleSpec]:
    return sorted(rules, key=lambda rule: (rule.priority, rule.id))


def first_matching_rule(
    facts: TransactionFacts, sorted_rules: Sequence[RuleSpec]
) -> RuleSpec | None:
    """``sorted_rules`` must be ordered with ``sort_rules``."""
    return next((rule for rule in sorted_rules if rule_matches(rule, facts)), None)


def decide_category(
    current_source: CategorySource,
    facts: TransactionFacts,
    sorted_rules: Sequence[RuleSpec],
) -> CategoryDecision | None:
    """Decide a transaction's category (concept 6.1).

    Returns None (= keep as is) for manually categorized transactions: those
    are never changed by automatic categorization. A ``kept`` category is
    only replaced by a matching rule.
    """
    if current_source is CategorySource.MANUAL:
        return None
    rule = first_matching_rule(facts, sorted_rules)
    if rule is not None:
        return CategoryDecision(rule.category_id, CategorySource.RULE, rule.id)
    if current_source is CategorySource.KEPT:
        return None
    return CategoryDecision(None, CategorySource.NONE)
