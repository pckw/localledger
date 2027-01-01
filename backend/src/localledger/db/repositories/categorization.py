"""Queries used by the categorization service."""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from localledger.db.models import Category, Rule, Transaction
from localledger.db.repositories.splits import counted
from localledger.domain.enums import CategorySource
from localledger.domain.rules import Condition, RuleSpec, TransactionFacts


def rule_to_spec(rule: Rule) -> RuleSpec:
    return RuleSpec(
        id=rule.id,
        category_id=rule.category_id,
        priority=rule.priority,
        active=rule.active,
        conditions=tuple(Condition(c.field, c.operator, c.value) for c in rule.conditions),
    )


def load_rule_specs(session: Session) -> list[RuleSpec]:
    rules = session.scalars(select(Rule).options(selectinload(Rule.conditions)))
    return [rule_to_spec(rule) for rule in rules]


def facts_of(transaction: Transaction) -> TransactionFacts:
    return TransactionFacts(
        counterparty=transaction.counterparty,
        purpose=transaction.purpose,
        booking_text=transaction.booking_text,
        counterparty_iban=transaction.counterparty_iban,
        amount_cents=transaction.amount_cents,
    )


def active_categories(session: Session) -> list[Category]:
    return list(
        session.scalars(select(Category).where(Category.archived.is_(False)).order_by(Category.id))
    )


def transactions(
    session: Session,
    account_id: int | None = None,
    transaction_ids: Sequence[int] | None = None,
    include_manual: bool = True,
) -> list[Transaction]:
    """Transactions that can have a category (not the originals of split ones)."""
    query = select(Transaction).where(counted()).order_by(Transaction.id)
    if account_id is not None:
        query = query.where(Transaction.account_id == account_id)
    if transaction_ids is not None:
        query = query.where(Transaction.id.in_(transaction_ids))
    if not include_manual:
        query = query.where(Transaction.category_source != CategorySource.MANUAL)
    return list(session.scalars(query))
