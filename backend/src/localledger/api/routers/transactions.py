from datetime import UTC, date, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from localledger.api.deps import SessionDep
from localledger.api.schemas.common import CountResponse
from localledger.api.schemas.transactions import (
    BulkCategorizeIn,
    CounterpartyGroupOut,
    DeleteTransactionsIn,
    SplitIn,
    SplitOut,
    TransactionOut,
    TransactionPageOut,
    TransactionUpdateIn,
)
from localledger.db.models import Transaction
from localledger.services import (
    categorization_service,
    report_service,
    split_service,
    transaction_service,
)
from localledger.services.split_service import SplitPart
from localledger.services.transaction_service import Direction, TransactionFilter

router = APIRouter(prefix="/transactions", tags=["transactions"])


def transaction_filter(
    session: SessionDep,
    from_: Annotated[date | None, Query(alias="from")] = None,
    to: date | None = None,
    category_id: Annotated[list[int] | None, Query()] = None,
    include_subcategories: bool = True,
    uncategorized: bool = False,
    q: str | None = None,
    direction: Direction | None = None,
    account_id: int | None = None,
    counterparty: Annotated[
        str | None, Query(description="Exakte Gegenpartei (wie in by-counterparty)")
    ] = None,
) -> TransactionFilter:
    ids: list[int] = []
    for cid in category_id or []:
        ids.extend(
            report_service.drilldown_category_ids(session, cid) if include_subcategories else [cid]
        )
    return TransactionFilter(
        start=from_,
        end=to,
        category_ids=tuple(dict.fromkeys(ids)),
        uncategorized=uncategorized,
        text=q,
        direction=direction,
        account_id=account_id,
        counterparty=counterparty,
    )


FilterDep = Annotated[TransactionFilter, Depends(transaction_filter)]


@router.get("")
def list_transactions(
    session: SessionDep,
    filters: FilterDep,
    limit: Annotated[int, Query(ge=1, le=transaction_service.MAX_PAGE_SIZE)] = 100,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> TransactionPageOut:
    """Transactions, newest first. ``category_id`` may be repeated (subcategories are
    included by default); with ``uncategorized=true`` transactions without category
    are included too."""
    page = transaction_service.list_transactions(session, filters, limit, offset)
    return TransactionPageOut(
        items=[TransactionOut.model_validate(t) for t in page.items],
        total=page.total,
        limit=limit,
        offset=offset,
    )


@router.get("/by-counterparty")
def counterparty_groups(session: SessionDep, filters: FilterDep) -> list[CounterpartyGroupOut]:
    """Grouped by counterparty for the initial categorization (same filters as the list)."""
    return [
        CounterpartyGroupOut.model_validate(g.__dict__)
        for g in transaction_service.counterparty_groups(session, filters)
    ]


@router.patch("/{transaction_id}")
def update_transaction(
    transaction_id: int, body: TransactionUpdateIn, session: SessionDep
) -> TransactionOut:
    transaction = transaction_service.get_transaction(session, transaction_id)
    sent = body.model_fields_set
    if "note" in sent:
        transaction_service.set_note(session, transaction_id, body.note)
    if body.reset_category:
        categorization_service.reset_to_automatic(session, [transaction_id])
    elif "category_id" in sent:
        categorization_service.set_manual_category(session, [transaction_id], body.category_id)
    session.commit()
    return TransactionOut.model_validate(transaction)


def _split_out(original: Transaction) -> SplitOut:
    return SplitOut(
        original=TransactionOut.model_validate(original),
        parts=[TransactionOut.model_validate(part) for part in original.split_parts],
    )


@router.get("/{transaction_id}/split")
def get_split(transaction_id: int, session: SessionDep) -> SplitOut:
    """The original transaction and its parts; also works with the id of a part."""
    return _split_out(split_service.get_original(session, transaction_id))


@router.put("/{transaction_id}/split")
def save_split(transaction_id: int, body: SplitIn, session: SessionDep) -> SplitOut:
    """Split a transaction or replace the parts of a split one."""
    original = split_service.save_split(
        session,
        transaction_id,
        [SplitPart(p.amount_cents, p.category_id, p.note, p.id) for p in body.parts],
    )
    session.commit()
    return _split_out(original)


@router.delete("/{transaction_id}/split", status_code=status.HTTP_204_NO_CONTENT)
def remove_split(transaction_id: int, session: SessionDep) -> None:
    """Undo a split; the original transaction is back with its former category."""
    split_service.remove_split(session, transaction_id)
    session.commit()


@router.post("/delete")
def delete_transactions(body: DeleteTransactionsIn, session: SessionDep) -> CountResponse:
    """Delete transactions; importing them again later skips them."""
    count = transaction_service.delete_transactions(
        session,
        body.transaction_ids,
        now=datetime.now(UTC).replace(tzinfo=None),
    )
    session.commit()
    return CountResponse(count=count)


@router.post("/bulk-categorize")
def bulk_categorize(body: BulkCategorizeIn, session: SessionDep) -> CountResponse:
    """Set one category by hand for many transactions."""
    count = categorization_service.set_manual_category(
        session, body.transaction_ids, body.category_id
    )
    session.commit()
    return CountResponse(count=count)
