"""Enumerations shared by the domain model and persistence."""

from enum import StrEnum


class CategoryKind(StrEnum):
    EXPENSE = "expense"
    INCOME = "income"
    TRANSFER = "transfer"


class CategorySource(StrEnum):
    """Where a transaction's category came from (see concept 6.1)."""

    MANUAL = "manual"
    RULE = "rule"
    #: Automatic, but no rule applies any more (its rule was deleted or the
    #: manual mark was removed): kept until a rule matches.
    KEPT = "kept"
    NONE = "none"


class RuleField(StrEnum):
    COUNTERPARTY = "counterparty"
    PURPOSE = "purpose"
    BOOKING_TEXT = "booking_text"
    COUNTERPARTY_IBAN = "counterparty_iban"
    AMOUNT = "amount"
    DIRECTION = "direction"


class RuleOperator(StrEnum):
    CONTAINS = "contains"
    EQUALS = "equals"
    STARTS_WITH = "starts_with"
    REGEX = "regex"
    BETWEEN = "between"
    IS = "is"
