from fastapi import APIRouter, status

from localledger.api.deps import SessionDep
from localledger.api.schemas.categories import CategoryCreateIn, CategoryOut, CategoryUpdateIn
from localledger.services import category_service
from localledger.services.category_service import UNSET, CategoryUsage

router = APIRouter(prefix="/categories", tags=["categories"])


def _out(usage: CategoryUsage) -> CategoryOut:
    category = usage.category
    return CategoryOut(
        id=category.id,
        name=category.name,
        parent_id=category.parent_id,
        kind=category.kind,
        color=category.color,
        sort_order=category.sort_order,
        archived=category.archived,
        running_cost=category.running_cost,
        running_cost_manual_cents=category.running_cost_manual_cents,
        running_cost_manual_year_cents=category.running_cost_manual_year_cents,
        transaction_count=usage.transaction_count,
        rule_count=usage.rule_count,
    )


def _one(session: SessionDep, category_id: int) -> CategoryOut:
    return next(
        _out(u) for u in category_service.list_categories(session) if u.category.id == category_id
    )


@router.get("")
def list_categories(session: SessionDep) -> list[CategoryOut]:
    """All categories incl. archived ones (flat; ``parent_id`` gives the tree)."""
    return [_out(u) for u in category_service.list_categories(session)]


@router.post("", status_code=status.HTTP_201_CREATED)
def create_category(body: CategoryCreateIn, session: SessionDep) -> CategoryOut:
    category = category_service.create_category(
        session,
        name=body.name,
        parent_id=body.parent_id,
        kind=body.kind,
        color=body.color,
        sort_order=body.sort_order,
    )
    session.commit()
    return _one(session, category.id)


@router.patch("/{category_id}")
def update_category(category_id: int, body: CategoryUpdateIn, session: SessionDep) -> CategoryOut:
    sent = body.model_fields_set
    category_service.update_category(
        session,
        category_id,
        name=body.name,
        parent_id=body.parent_id if "parent_id" in sent else UNSET,
        kind=body.kind,
        color=body.color if "color" in sent else UNSET,
        sort_order=body.sort_order,
        archived=body.archived,
        running_cost=body.running_cost,
        running_cost_manual_cents=(
            body.running_cost_manual_cents if "running_cost_manual_cents" in sent else UNSET
        ),
        running_cost_manual_year_cents=(
            body.running_cost_manual_year_cents
            if "running_cost_manual_year_cents" in sent
            else UNSET
        ),
    )
    session.commit()
    return _one(session, category_id)


@router.delete("/{category_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_category(category_id: int, session: SessionDep) -> None:
    """Delete with subcategories; their transactions become uncategorized, their rules go."""
    category_service.delete_category(session, category_id)
    session.commit()
