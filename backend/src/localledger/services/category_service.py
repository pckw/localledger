"""Managing categories (two levels: main category > subcategory)."""

from dataclasses import dataclass
from enum import Enum, auto

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from localledger.db.models import Category, Rule, Transaction
from localledger.db.repositories.splits import counted
from localledger.domain.enums import CategoryKind, CategorySource
from localledger.domain.normalize import normalize_text
from localledger.domain.running_costs import monthly_from_yearly, yearly_from_monthly
from localledger.services.errors import ConflictError, InvalidRequestError, NotFoundError


class Unset(Enum):
    """Marker for "field not given" where ``None`` is a valid value."""

    UNSET = auto()


UNSET = Unset.UNSET


@dataclass(frozen=True)
class CategoryUsage:
    category: Category
    transaction_count: int
    rule_count: int


def list_categories(session: Session) -> list[CategoryUsage]:
    """All categories incl. archived ones, main categories first by sort order."""
    transaction_counts: dict[int | None, int] = {
        key: value
        for key, value in session.execute(
            select(Transaction.category_id, func.count(Transaction.id))
            .where(counted())
            .group_by(Transaction.category_id)
        )
    }
    rule_counts: dict[int, int] = {
        key: value
        for key, value in session.execute(
            select(Rule.category_id, func.count(Rule.id)).group_by(Rule.category_id)
        )
    }
    categories = session.scalars(select(Category).order_by(Category.sort_order, Category.id))
    return [
        CategoryUsage(c, transaction_counts.get(c.id, 0), rule_counts.get(c.id, 0))
        for c in categories
    ]


def get_category(session: Session, category_id: int) -> Category:
    category = session.get(Category, category_id)
    if category is None:
        raise NotFoundError(f"Kategorie {category_id} existiert nicht.")
    return category


def _clean_name(name: str) -> str:
    cleaned = " ".join(name.split())
    if not cleaned:
        raise InvalidRequestError("Der Name darf nicht leer sein.")
    return cleaned


def _check_parent(session: Session, category: Category | None, parent_id: int | None) -> None:
    if parent_id is None:
        return
    parent = get_category(session, parent_id)
    if parent.parent_id is not None:
        raise InvalidRequestError("Unterkategorien können keine eigenen Unterkategorien haben.")
    if category is not None:
        if parent.id == category.id:
            raise InvalidRequestError("Eine Kategorie kann nicht ihre eigene Oberkategorie sein.")
        if category.children:
            raise InvalidRequestError(
                "Eine Kategorie mit Unterkategorien kann nicht verschoben werden."
            )


def _check_unique(
    session: Session, name: str, parent_id: int | None, exclude_id: int | None
) -> None:
    siblings = session.scalars(
        select(Category).where(
            Category.parent_id.is_(None) if parent_id is None else Category.parent_id == parent_id
        )
    )
    for sibling in siblings:
        if sibling.id != exclude_id and normalize_text(sibling.name) == normalize_text(name):
            raise ConflictError(f"Eine Kategorie „{name}“ gibt es an dieser Stelle schon.")


def create_category(
    session: Session,
    name: str,
    parent_id: int | None = None,
    kind: CategoryKind | None = None,
    color: str | None = None,
    sort_order: int | None = None,
) -> Category:
    """Create a category; subcategories inherit kind, color and running costs."""
    clean = _clean_name(name)
    _check_parent(session, None, parent_id)
    _check_unique(session, clean, parent_id, None)
    parent = get_category(session, parent_id) if parent_id is not None else None
    if kind is None:
        if parent is None:
            raise InvalidRequestError("Für eine Hauptkategorie muss die Art angegeben werden.")
        kind = parent.kind
    if sort_order is None:
        current_max = session.scalar(
            select(func.max(Category.sort_order)).where(
                Category.parent_id.is_(None)
                if parent_id is None
                else Category.parent_id == parent_id
            )
        )
        sort_order = (current_max or 0) + 1
    category = Category(
        name=clean,
        parent_id=parent_id,
        kind=kind,
        color=color if color is not None else (parent.color if parent else None),
        sort_order=sort_order,
        archived=False,
        running_cost=parent.running_cost if parent is not None else False,
    )
    session.add(category)
    session.flush()
    return category


def update_category(
    session: Session,
    category_id: int,
    *,
    name: str | None = None,
    parent_id: int | Unset | None = UNSET,
    kind: CategoryKind | None = None,
    color: str | Unset | None = UNSET,
    sort_order: int | None = None,
    archived: bool | None = None,
    running_cost: bool | None = None,
    running_cost_manual_cents: int | Unset | None = UNSET,
    running_cost_manual_year_cents: int | Unset | None = UNSET,
) -> Category:
    """Change the given fields. ``parent_id=None`` makes it a main category.

    ``running_cost`` on a main category also applies to its subcategories,
    which can be changed individually afterwards. The manual values only
    concern the running costs report, never transactions. Setting the one per
    month or year also sets the other, ``None`` clears both.
    """
    if not isinstance(running_cost_manual_cents, Unset) and not isinstance(
        running_cost_manual_year_cents, Unset
    ):
        raise InvalidRequestError("Bitte nur den Monatswert oder nur den Jahreswert angeben.")
    category = get_category(session, category_id)
    new_parent_id = category.parent_id
    if not isinstance(parent_id, Unset):
        _check_parent(session, category, parent_id)
        new_parent_id = parent_id
    new_name = _clean_name(name) if name is not None else category.name
    if name is not None or not isinstance(parent_id, Unset):
        _check_unique(session, new_name, new_parent_id, category.id)
    category.name = new_name
    category.parent_id = new_parent_id
    if kind is not None:
        category.kind = kind
    if not isinstance(color, Unset):
        category.color = color
    if sort_order is not None:
        category.sort_order = sort_order
    if archived is not None:
        category.archived = archived
    if running_cost is not None:
        category.running_cost = running_cost
        for child in category.children:
            child.running_cost = running_cost
    if not isinstance(running_cost_manual_cents, Unset):
        month = running_cost_manual_cents
        category.running_cost_manual_cents = month
        category.running_cost_manual_year_cents = (
            None if month is None else yearly_from_monthly(month)
        )
    if not isinstance(running_cost_manual_year_cents, Unset):
        year = running_cost_manual_year_cents
        category.running_cost_manual_year_cents = year
        category.running_cost_manual_cents = None if year is None else monthly_from_yearly(year)
    session.flush()
    return category


@dataclass(frozen=True)
class CategoryDeletion:
    categories: int
    transactions_uncategorized: int
    rules_deleted: int


def delete_category(session: Session, category_id: int) -> CategoryDeletion:
    """Delete a category together with its subcategories.

    Their transactions become uncategorized with source ``none`` - also
    manually categorized ones - so a later rule run may categorize them again.
    Rules targeting them are deleted.
    """
    category = get_category(session, category_id)
    ids = [category.id, *(child.id for child in category.children)]
    in_categories = Transaction.category_id.in_(ids)
    affected = session.scalar(select(func.count(Transaction.id)).where(counted(), in_categories))
    # Including the originals of split transactions, which are not counted.
    transactions = list(session.scalars(select(Transaction).where(in_categories)))
    for transaction in transactions:
        transaction.category_id = None
        transaction.category_source = CategorySource.NONE
        transaction.rule_id = None
    rules = list(session.scalars(select(Rule).where(Rule.category_id.in_(ids))))
    for rule in rules:
        # Transactions of these rules are among the ones above.
        session.delete(rule)
    session.flush()
    for child in list(category.children):
        session.delete(child)
    session.flush()
    session.delete(category)
    session.flush()
    return CategoryDeletion(
        categories=len(ids), transactions_uncategorized=affected or 0, rules_deleted=len(rules)
    )
