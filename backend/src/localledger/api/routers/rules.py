from fastapi import APIRouter, status
from sqlalchemy import select

from localledger.api.deps import SessionDep
from localledger.api.schemas.common import CountResponse
from localledger.api.schemas.rules import (
    AppliedRuleOut,
    ConditionModel,
    PreviousCategoryModel,
    ReorderIn,
    RevertRuleIn,
    RuleIn,
    RuleOut,
    RuleSuggestionOut,
    RuleTestIn,
    RuleTestOut,
    RuleUpdateIn,
)
from localledger.db.models import Rule
from localledger.domain.rules import Condition
from localledger.services import categorization_service as svc
from localledger.services.errors import NotFoundError

router = APIRouter(prefix="/rules", tags=["rules"])


def _conditions(models: list[ConditionModel]) -> tuple[Condition, ...]:
    return tuple(Condition(m.field, m.operator, m.value) for m in models)


def _draft(body: RuleIn) -> svc.RuleDraft:
    return svc.RuleDraft(
        name=body.name,
        category_id=body.category_id,
        conditions=_conditions(body.conditions),
        priority=body.priority,
        active=body.active,
        created_from_transaction_id=body.created_from_transaction_id,
    )


def _get(session: SessionDep, rule_id: int) -> Rule:
    rule = session.get(Rule, rule_id)
    if rule is None:
        raise NotFoundError(f"Regel {rule_id} existiert nicht.")
    return rule


@router.get("")
def list_rules(session: SessionDep) -> list[RuleOut]:
    """All rules ordered by priority (the first matching rule wins)."""
    rules = session.scalars(select(Rule).order_by(Rule.priority, Rule.id))
    return [RuleOut.model_validate(r) for r in rules]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_rule(body: RuleIn, session: SessionDep) -> RuleOut:
    rule = svc.create_rule(session, _draft(body))
    session.commit()
    return RuleOut.model_validate(rule)


@router.post("/create-and-apply", status_code=status.HTTP_201_CREATED)
def create_and_apply_rule(body: RuleIn, session: SessionDep) -> AppliedRuleOut:
    """Create a rule and apply all rules; the answer contains what is needed to undo it."""
    applied = svc.create_and_apply_rule(session, _draft(body))
    session.commit()
    return AppliedRuleOut(
        rule=RuleOut.model_validate(applied.rule),
        previous=[PreviousCategoryModel.model_validate(p) for p in applied.previous],
    )


@router.post("/{rule_id}/revert")
def revert_rule(rule_id: int, body: RevertRuleIn, session: SessionDep) -> CountResponse:
    """Undo ``create-and-apply``: delete the rule and restore the former categories."""
    count = svc.revert_rule(
        session,
        rule_id,
        [svc.PreviousCategory(p.transaction_id, p.category_id, p.rule_id) for p in body.previous],
    )
    session.commit()
    return CountResponse(count=count)


@router.patch("/{rule_id}")
def update_rule(rule_id: int, body: RuleUpdateIn, session: SessionDep) -> RuleOut:
    rule = _get(session, rule_id)
    draft = svc.RuleDraft(
        name=body.name if body.name is not None else rule.name,
        category_id=body.category_id if body.category_id is not None else rule.category_id,
        conditions=(
            _conditions(body.conditions)
            if body.conditions is not None
            else tuple(Condition(c.field, c.operator, c.value) for c in rule.conditions)
        ),
        priority=body.priority if body.priority is not None else rule.priority,
        active=body.active if body.active is not None else rule.active,
        created_from_transaction_id=rule.created_from_transaction_id,
    )
    svc.update_rule(session, rule_id, draft)
    session.commit()
    return RuleOut.model_validate(rule)


@router.delete("/{rule_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_rule(rule_id: int, session: SessionDep) -> None:
    svc.delete_rule(session, rule_id)
    session.commit()


@router.post("/reorder")
def reorder_rules(body: ReorderIn, session: SessionDep) -> list[RuleOut]:
    """Set the order of rules (first = highest priority)."""
    svc.reorder_rules(session, body.rule_ids)
    session.commit()
    return list_rules(session)


@router.post("/test")
def test_rule(body: RuleTestIn, session: SessionDep) -> RuleTestOut:
    """How many transactions an unsaved (or changed) rule would hit. Writes nothing."""
    result = svc.evaluate_rule(session, _draft(body), rule_id=body.rule_id)
    return RuleTestOut.model_validate(result.__dict__)


@router.post("/apply")
def apply_rules(session: SessionDep) -> CountResponse:
    """Apply rules to all transactions not categorized by hand."""
    count = svc.categorize(session)
    session.commit()
    return CountResponse(count=count)


@router.get("/suggest")
def suggest_rule(transaction_id: int, session: SessionDep) -> RuleSuggestionOut:
    """Suggest a rule from a transaction ("Regel aus Umsatz erstellen")."""
    draft = svc.suggest_rule_from_transaction(session, transaction_id)
    return RuleSuggestionOut(
        name=draft.name,
        category_id=draft.category_id,
        conditions=[
            ConditionModel(field=c.field, operator=c.operator, value=c.value)
            for c in draft.conditions
        ],
        priority=draft.priority,
        active=draft.active,
        created_from_transaction_id=draft.created_from_transaction_id,
    )
