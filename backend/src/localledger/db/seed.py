"""Initial data that is created once on first start."""

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from localledger.db.models import Category
from localledger.domain.default_categories import DEFAULT_CATEGORIES


def seed_default_categories(session: Session) -> int:
    """Create the starter categories if no category exists yet.

    Returns the number of categories created (0 if any category already
    existed, so user changes are never overwritten).
    """
    if session.scalar(select(func.count()).select_from(Category)):
        return 0

    created = 0
    for main_index, template in enumerate(DEFAULT_CATEGORIES):
        parent = Category(
            name=template.name,
            kind=template.kind,
            color=template.color,
            sort_order=main_index,
            archived=False,
        )
        session.add(parent)
        created += 1
        for child_index, child_name in enumerate(template.children):
            session.add(
                Category(
                    name=child_name,
                    parent=parent,
                    kind=template.kind,
                    color=template.color,
                    sort_order=child_index,
                    archived=False,
                )
            )
            created += 1
    session.flush()
    return created
