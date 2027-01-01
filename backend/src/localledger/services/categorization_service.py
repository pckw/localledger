"""Categorization of transactions (concept chapter 6).

Order per transaction: manual category (never overwritten) -> own rules by
priority -> a kept category (from a deleted rule or a removed manual mark) ->
none.
The decision itself is the pure function ``domain.rules.decide_category``.

Functions here do not commit; the caller owns the transaction.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from localledger.db.models import Category, Rule, RuleCondition
from localledger.db.models import Transaction as TransactionModel
from localledger.db.repositories import categorization as repo
from localledger.domain.enums import CategorySource, RuleField, RuleOperator
from localledger.domain.rules import (
    Condition,
    RuleSpec,
    decide_category,
    rule_matches,
    sort_rules,
    validate_conditions,
)
from localledger.services.errors import InvalidRequestError, NotFoundError

# Ids of unsaved rules used for testing; never collides with database ids.
_UNSAVED_RULE_ID = -1


# Kept as the name for categorization-specific invalid requests.
CategorizationError = InvalidRequestError


@dataclass(frozen=True)
class RuleDraft:
    name: str
    category_id: int
    conditions: tuple[Condition, ...]
    priority: int = 100
    active: bool = True
    created_from_transaction_id: int | None = None


@dataclass(frozen=True)
class RuleTestResult:
    #: All transactions the rule's conditions match.
    matching_count: int
    #: Matching transactions whose category would change by applying rules
    #: (not manual and no higher-priority rule wins).
    would_change_count: int
    sample_transaction_ids: list[int]


@dataclass(frozen=True)
class PreviousCategory:
    """Automatic category of a transaction before a rule took it over."""

    transaction_id: int
    category_id: int | None
    rule_id: int | None


@dataclass(frozen=True)
class AppliedRule:
    rule: Rule
    #: One entry per transaction the new rule took over, to undo it.
    previous: list[PreviousCategory]


def categorize(
    session: Session,
    account_id: int | None = None,
    transaction_ids: Sequence[int] | None = None,
) -> int:
    """Apply automatic categorization; manual categories stay untouched.

    Without arguments all transactions are processed ("Regeln erneut
    anwenden"). Returns the number of transactions whose category, source or
    rule changed.
    """
    sorted_rules = sort_rules(repo.load_rule_specs(session))
    changed = 0
    for transaction in repo.transactions(
        session, account_id, transaction_ids, include_manual=False
    ):
        decision = decide_category(
            transaction.category_source, repo.facts_of(transaction), sorted_rules
        )
        if decision is None:
            continue
        new_state = (decision.category_id, decision.source, decision.rule_id)
        old_state = (transaction.category_id, transaction.category_source, transaction.rule_id)
        if new_state != old_state:
            transaction.category_id = decision.category_id
            transaction.category_source = decision.source
            transaction.rule_id = decision.rule_id
            changed += 1
    session.flush()
    return changed


def _get_category(session: Session, category_id: int) -> Category:
    category = session.get(Category, category_id)
    if category is None:
        raise NotFoundError(f"Kategorie {category_id} existiert nicht.")
    return category


def set_manual_category(
    session: Session, transaction_ids: Sequence[int], category_id: int | None
) -> int:
    """Set a category by hand (also bulk). ``None`` = explicitly uncategorized.

    Manual categories are never overwritten by rules.
    """
    if category_id is not None:
        _get_category(session, category_id)
    found = repo.transactions(session, transaction_ids=transaction_ids)
    missing = set(transaction_ids) - {t.id for t in found}
    if missing:
        raise NotFoundError(f"Umsätze nicht gefunden: {sorted(missing)}")
    for transaction in found:
        transaction.category_id = category_id
        transaction.category_source = CategorySource.MANUAL
        transaction.rule_id = None
    session.flush()
    return len(found)


def reset_to_automatic(session: Session, transaction_ids: Sequence[int]) -> int:
    """Remove the manual mark: the category is kept until a rule matches."""
    for transaction in repo.transactions(session, transaction_ids=transaction_ids):
        if transaction.category_source is CategorySource.MANUAL:
            transaction.category_source = (
                CategorySource.NONE if transaction.category_id is None else CategorySource.KEPT
            )
    session.flush()
    categorize(session, transaction_ids=transaction_ids)
    return len(transaction_ids)


def _apply_draft(session: Session, rule: Rule, draft: RuleDraft) -> None:
    validate_conditions(draft.conditions)
    _get_category(session, draft.category_id)
    rule.name = draft.name.strip() or "Regel"
    rule.category_id = draft.category_id
    rule.priority = draft.priority
    rule.active = draft.active
    rule.created_from_transaction_id = draft.created_from_transaction_id
    rule.conditions = [
        RuleCondition(field=c.field, operator=c.operator, value=c.value) for c in draft.conditions
    ]


def create_rule(session: Session, draft: RuleDraft) -> Rule:
    rule = Rule()
    _apply_draft(session, rule, draft)
    session.add(rule)
    session.flush()
    return rule


def create_and_apply_rule(session: Session, draft: RuleDraft) -> AppliedRule:
    """Create a rule, apply all rules and remember what the new one changed."""
    before = {
        t.id: PreviousCategory(t.id, t.category_id, t.rule_id)
        for t in repo.transactions(session, include_manual=False)
    }
    rule = create_rule(session, draft)
    categorize(session)
    taken_over = session.scalars(
        select(TransactionModel.id)
        .where(TransactionModel.rule_id == rule.id)
        .order_by(TransactionModel.id)
    )
    return AppliedRule(rule, [before[transaction_id] for transaction_id in taken_over])


def revert_rule(session: Session, rule_id: int, previous: Sequence[PreviousCategory]) -> int:
    """Undo ``create_and_apply_rule``: delete the rule and restore the categories.

    Only transactions the rule still categorizes are restored, so later changes
    by hand stay. Returns the number of restored transactions.
    """
    owned = {
        t.id: t
        for t in session.scalars(
            select(TransactionModel).where(TransactionModel.rule_id == rule_id)
        )
    }
    delete_rule(session, rule_id)
    restored = 0
    for state in previous:
        transaction = owned.get(state.transaction_id)
        if transaction is None:
            continue
        # The former category or rule may have been deleted in the meantime.
        category = session.get(Category, state.category_id) if state.category_id else None
        rule = session.get(Rule, state.rule_id) if state.rule_id else None
        transaction.category_id = category.id if category is not None else None
        transaction.rule_id = rule.id if rule is not None and category is not None else None
        if category is None:
            transaction.category_source = CategorySource.NONE
        elif transaction.rule_id is None:
            transaction.category_source = CategorySource.KEPT
        else:
            transaction.category_source = CategorySource.RULE
        restored += 1
    session.flush()
    return restored


def update_rule(session: Session, rule_id: int, draft: RuleDraft) -> Rule:
    rule = session.get(Rule, rule_id)
    if rule is None:
        raise NotFoundError(f"Regel {rule_id} existiert nicht.")
    _apply_draft(session, rule, draft)
    session.flush()
    return rule


def delete_rule(session: Session, rule_id: int) -> None:
    """Delete a rule. Transactions it categorized keep their category.

    They stay automatically categorized (source ``kept``): another matching
    rule may change them later, otherwise the category stays.
    """
    rule = session.get(Rule, rule_id)
    if rule is None:
        raise NotFoundError(f"Regel {rule_id} existiert nicht.")
    for transaction in session.scalars(
        select(TransactionModel).where(TransactionModel.rule_id == rule_id)
    ):
        transaction.rule_id = None
        transaction.category_source = CategorySource.KEPT
    session.delete(rule)
    session.flush()


def reorder_rules(session: Session, rule_ids_in_order: Sequence[int]) -> None:
    """Set priorities 10, 20, ... in the given order (drag & drop in the UI)."""
    for position, rule_id in enumerate(rule_ids_in_order, start=1):
        rule = session.get(Rule, rule_id)
        if rule is None:
            raise NotFoundError(f"Regel {rule_id} existiert nicht.")
        rule.priority = position * 10
    session.flush()


def evaluate_rule(session: Session, draft: RuleDraft, rule_id: int | None = None) -> RuleTestResult:
    """Count how many transactions an (unsaved or changed) rule would hit."""
    validate_conditions(draft.conditions)
    candidate = RuleSpec(
        id=rule_id if rule_id is not None else _UNSAVED_RULE_ID,
        category_id=draft.category_id,
        priority=draft.priority,
        active=True,
        conditions=draft.conditions,
    )
    others = [spec for spec in repo.load_rule_specs(session) if spec.id != candidate.id]
    sorted_rules = sort_rules([*others, candidate])

    matching: list[int] = []
    would_change = 0
    for transaction in repo.transactions(session):
        facts = repo.facts_of(transaction)
        if not rule_matches(candidate, facts):
            continue
        matching.append(transaction.id)
        decision = decide_category(transaction.category_source, facts, sorted_rules)
        if (
            decision is not None
            and decision.rule_id == candidate.id
            and (transaction.category_id != draft.category_id)
        ):
            would_change += 1
    return RuleTestResult(
        matching_count=len(matching),
        would_change_count=would_change,
        sample_transaction_ids=matching[:20],
    )


def suggest_rule_from_transaction(session: Session, transaction_id: int) -> RuleDraft:
    """Propose "counterparty equals ..." plus direction for "Regel aus Umsatz erstellen"."""
    transaction = session.get(TransactionModel, transaction_id)
    if transaction is None:
        raise NotFoundError(f"Umsatz {transaction_id} existiert nicht.")
    if transaction.category_id is None:
        raise CategorizationError("Der Umsatz hat noch keine Kategorie.")
    conditions: list[Condition] = []
    if transaction.counterparty.strip():
        conditions.append(
            Condition(RuleField.COUNTERPARTY, RuleOperator.EQUALS, transaction.counterparty.strip())
        )
    elif transaction.purpose.strip():
        conditions.append(
            Condition(RuleField.PURPOSE, RuleOperator.CONTAINS, transaction.purpose.strip())
        )
    else:
        raise CategorizationError("Der Umsatz hat weder Gegenpartei noch Verwendungszweck.")
    direction = "expense" if transaction.amount_cents < 0 else "income"
    conditions.append(Condition(RuleField.DIRECTION, RuleOperator.IS, direction))
    return RuleDraft(
        name=transaction.counterparty.strip() or transaction.purpose.strip()[:50],
        category_id=transaction.category_id,
        conditions=tuple(conditions),
        created_from_transaction_id=transaction.id,
    )
