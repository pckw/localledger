from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from localledger.db.models import Category, Rule, Transaction
from localledger.domain.enums import CategorySource, RuleField, RuleOperator
from localledger.domain.rules import Condition, RuleValidationError
from localledger.services import categorization_service as svc
from localledger.services.categorization_service import CategorizationError, RuleDraft
from localledger.services.errors import NotFoundError
from localledger.services.import_service import ImportFile, commit_import

FIXTURE = Path(__file__).parent.parent / "fixtures" / "Umsatzübersicht_anonym.csv"
F, Op = RuleField, RuleOperator


@pytest.fixture
def imported(session: Session) -> int:
    """Import the fixture; returns the account id."""
    return commit_import(session, [ImportFile("fixture.csv", FIXTURE.read_bytes())]).account_id


def category_id(session: Session, name: str) -> int:
    return session.scalars(select(Category.id).where(Category.name == name)).one()


def tx(session: Session, counterparty: str) -> Transaction:
    return session.scalars(
        select(Transaction).where(Transaction.counterparty == counterparty).limit(1)
    ).one()


def draft(
    session: Session, category: str, *conditions: Condition, priority: int = 100
) -> RuleDraft:
    return RuleDraft(
        name=category,
        category_id=category_id(session, category),
        conditions=conditions,
        priority=priority,
    )


def test_import_ignores_bank_categories(session: Session, imported: int) -> None:
    # The export has a bank category "Lebensmittel" for REWE; it is not used.
    rewe = tx(session, "REWE Markt GmbH")
    assert (rewe.category_id, rewe.category_source) == (None, CategorySource.NONE)


def test_rules_categorize_and_apply_reports_changes(session: Session, imported: int) -> None:
    svc.create_rule(
        session,
        draft(
            session,
            "Erstattungen",
            Condition(F.BOOKING_TEXT, Op.EQUALS, "Dauerauftragsgutschrift"),
            Condition(F.COUNTERPARTY, Op.EQUALS, "max mustermann"),
        ),
    )
    svc.create_rule(
        session,
        draft(
            session,
            "Kommunikation & Unterhaltung",
            Condition(F.COUNTERPARTY, Op.CONTAINS, "action arena"),
        ),
    )

    assert svc.categorize(session) == 2
    netflix = tx(session, "Max Mustermann")
    assert netflix.category_source is CategorySource.RULE
    assert netflix.category_id == category_id(session, "Erstattungen")
    assert netflix.rule_id is not None
    arena = tx(session, "BESUCH ACTION ARENA")
    assert arena.category_id == category_id(session, "Kommunikation & Unterhaltung")

    # Applying again changes nothing.
    assert svc.categorize(session) == 0


def test_manual_category_is_never_overwritten(session: Session, imported: int) -> None:
    rewe = tx(session, "REWE Markt GmbH")
    svc.set_manual_category(session, [rewe.id], category_id(session, "Drogerie"))
    svc.create_rule(
        session,
        draft(session, "Ausgehen", Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"), priority=0),
    )

    svc.categorize(session)
    svc.categorize(session, transaction_ids=[rewe.id])

    assert rewe.category_source is CategorySource.MANUAL
    assert rewe.category_id == category_id(session, "Drogerie")


def test_manual_uncategorized_also_stays(session: Session, imported: int) -> None:
    rewe = tx(session, "REWE Markt GmbH")
    svc.set_manual_category(session, [rewe.id], None)
    svc.categorize(session)
    assert (rewe.category_id, rewe.category_source) == (None, CategorySource.MANUAL)


def test_removing_manual_mark_keeps_category_until_a_rule_matches(
    session: Session, imported: int
) -> None:
    rewe = tx(session, "REWE Markt GmbH")
    drogerie = category_id(session, "Drogerie")
    svc.set_manual_category(session, [rewe.id], drogerie)
    svc.reset_to_automatic(session, [rewe.id])
    assert (rewe.category_id, rewe.category_source) == (drogerie, CategorySource.KEPT)

    rule = svc.create_rule(
        session, draft(session, "Lebensmittel", Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"))
    )
    svc.categorize(session)
    assert (rewe.category_id, rewe.rule_id) == (category_id(session, "Lebensmittel"), rule.id)


def test_removing_manual_none_makes_it_automatic(session: Session, imported: int) -> None:
    rewe = tx(session, "REWE Markt GmbH")
    svc.set_manual_category(session, [rewe.id], None)
    svc.reset_to_automatic(session, [rewe.id])
    assert (rewe.category_id, rewe.category_source) == (None, CategorySource.NONE)


def test_bulk_manual_category(session: Session, imported: int) -> None:
    ids = list(
        session.scalars(select(Transaction.id).where(Transaction.counterparty == "Café Muster"))
    )
    assert svc.set_manual_category(session, ids, category_id(session, "Ausgehen")) == 2
    with pytest.raises(NotFoundError):
        svc.set_manual_category(session, [999999], None)
    with pytest.raises(NotFoundError):
        svc.set_manual_category(session, ids, 999999)


def test_priority_and_reorder(session: Session, imported: int) -> None:
    broad = svc.create_rule(
        session,
        draft(session, "Lebenshaltung", Condition(F.DIRECTION, Op.IS, "expense"), priority=10),
    )
    narrow = svc.create_rule(
        session,
        draft(session, "Ausgehen", Condition(F.COUNTERPARTY, Op.CONTAINS, "café"), priority=20),
    )
    svc.categorize(session)
    assert tx(session, "Café Muster").rule_id == broad.id

    svc.reorder_rules(session, [narrow.id, broad.id])
    assert (narrow.priority, broad.priority) == (10, 20)
    svc.categorize(session)
    assert tx(session, "Café Muster").rule_id == narrow.id
    assert tx(session, "REWE Markt GmbH").rule_id == broad.id


def test_evaluate_rule_counts_matches_without_writing(session: Session, imported: int) -> None:
    rewe = tx(session, "REWE Markt GmbH")
    svc.set_manual_category(session, [rewe.id], category_id(session, "Drogerie"))

    result = svc.evaluate_rule(
        session, draft(session, "Freizeit", Condition(F.PURPOSE, Op.CONTAINS, "visa"))
    )
    # REWE, 2x Café, Action Arena match; REWE is manual and would not change.
    assert result.matching_count == 4
    assert result.would_change_count == 3
    assert len(result.sample_transaction_ids) == 4
    assert session.scalars(select(Rule)).all() == []
    assert tx(session, "Café Muster").category_source is CategorySource.NONE


def test_evaluate_rule_respects_higher_priority_rules(session: Session, imported: int) -> None:
    svc.create_rule(
        session,
        draft(session, "Ausgehen", Condition(F.COUNTERPARTY, Op.CONTAINS, "café"), priority=1),
    )
    result = svc.evaluate_rule(
        session, draft(session, "Freizeit", Condition(F.PURPOSE, Op.CONTAINS, "visa"), priority=50)
    )
    assert result.matching_count == 4
    assert result.would_change_count == 2  # REWE and Action Arena; Café is won by the other rule


def test_invalid_rule_is_rejected(session: Session, imported: int) -> None:
    with pytest.raises(RuleValidationError):
        svc.create_rule(session, draft(session, "Ausgehen", Condition(F.PURPOSE, Op.REGEX, "(")))
    with pytest.raises(RuleValidationError):
        svc.create_rule(session, draft(session, "Ausgehen"))
    with pytest.raises(NotFoundError):
        svc.create_rule(
            session,
            RuleDraft("x", 999999, (Condition(F.PURPOSE, Op.CONTAINS, "a"),)),
        )


def test_update_and_delete_rule(session: Session, imported: int) -> None:
    rule = svc.create_rule(
        session, draft(session, "Ausgehen", Condition(F.COUNTERPARTY, Op.CONTAINS, "rewe"))
    )
    svc.update_rule(
        session,
        rule.id,
        draft(session, "Freizeit", Condition(F.COUNTERPARTY, Op.CONTAINS, "arena")),
    )
    assert [c.value for c in rule.conditions] == ["arena"]
    svc.categorize(session)
    arena = tx(session, "BESUCH ACTION ARENA")
    assert arena.category_id == category_id(session, "Freizeit")

    svc.delete_rule(session, rule.id)
    # The category stays, still counted as automatic (not manual).
    freizeit = category_id(session, "Freizeit")
    assert (arena.category_id, arena.rule_id) == (freizeit, None)
    assert arena.category_source is CategorySource.KEPT
    # Without another matching rule it is kept ...
    svc.categorize(session)
    assert (arena.category_id, arena.category_source) == (freizeit, CategorySource.KEPT)
    # ... but another rule may take it over.
    other = svc.create_rule(
        session, draft(session, "Ausgehen", Condition(F.COUNTERPARTY, Op.CONTAINS, "arena"))
    )
    svc.categorize(session)
    assert (arena.category_id, arena.rule_id) == (category_id(session, "Ausgehen"), other.id)


def test_suggest_rule_from_transaction(session: Session, imported: int) -> None:
    rewe = tx(session, "REWE Markt GmbH")
    svc.set_manual_category(session, [rewe.id], category_id(session, "Lebensmittel"))
    suggestion = svc.suggest_rule_from_transaction(session, rewe.id)
    assert suggestion.category_id == category_id(session, "Lebensmittel")
    assert suggestion.conditions == (
        Condition(F.COUNTERPARTY, Op.EQUALS, "REWE Markt GmbH"),
        Condition(F.DIRECTION, Op.IS, "expense"),
    )
    assert suggestion.created_from_transaction_id == rewe.id
    assert svc.evaluate_rule(session, suggestion).matching_count == 1

    netflix = tx(session, "Max Mustermann")
    with pytest.raises(CategorizationError):
        svc.suggest_rule_from_transaction(session, netflix.id)  # no category yet


def test_new_rule_can_be_reverted_exactly(session: Session, imported: int) -> None:
    rewe = tx(session, "REWE Markt GmbH")
    cafe, other_cafe = session.scalars(
        select(Transaction).where(Transaction.counterparty == "Café Muster")
    ).all()
    arena = tx(session, "BESUCH ACTION ARENA")
    drogerie = category_id(session, "Drogerie")
    # Before: kept, by another rule (lower priority) and uncategorized.
    svc.set_manual_category(session, [rewe.id], drogerie)
    svc.reset_to_automatic(session, [rewe.id])
    cafe_rule = svc.create_rule(
        session, draft(session, "Ausgehen", Condition(F.COUNTERPARTY, Op.CONTAINS, "muster"))
    )
    svc.categorize(session)
    assert (cafe.rule_id, arena.category_id) == (cafe_rule.id, None)

    applied = svc.create_and_apply_rule(
        session,
        draft(
            session,
            "Urlaub",
            Condition(F.COUNTERPARTY, Op.REGEX, "rewe|café|arena"),
            priority=1,
        ),
    )
    assert {rewe.id, cafe.id, other_cafe.id, arena.id} <= {
        p.transaction_id for p in applied.previous
    }
    assert rewe.rule_id == arena.rule_id == applied.rule.id
    # A later choice by hand survives the undo.
    svc.set_manual_category(session, [other_cafe.id], drogerie)

    count = svc.revert_rule(session, applied.rule.id, applied.previous)

    assert count == len(applied.previous) - 1
    assert (rewe.category_id, rewe.category_source) == (drogerie, CategorySource.KEPT)
    assert (cafe.rule_id, cafe.category_source) == (cafe_rule.id, CategorySource.RULE)
    assert (arena.category_id, arena.category_source) == (None, CategorySource.NONE)
    assert (other_cafe.category_id, other_cafe.category_source) == (
        drogerie,
        CategorySource.MANUAL,
    )
    with pytest.raises(NotFoundError):
        svc.revert_rule(session, applied.rule.id, applied.previous)
