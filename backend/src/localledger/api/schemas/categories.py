from pydantic import Field

from localledger.api.schemas.common import ApiModel
from localledger.domain.enums import CategoryKind

#: Far above any real amount, but safe for sums in SQLite and JavaScript.
MAX_MANUAL_CENTS = 10**12


class CategoryOut(ApiModel):
    id: int
    name: str
    parent_id: int | None
    kind: CategoryKind
    color: str | None
    sort_order: int
    archived: bool
    running_cost: bool
    running_cost_manual_cents: int | None
    running_cost_manual_year_cents: int | None
    transaction_count: int
    rule_count: int


class CategoryCreateIn(ApiModel):
    name: str
    parent_id: int | None = None
    #: Required for main categories; subcategories inherit it.
    kind: CategoryKind | None = None
    color: str | None = None
    sort_order: int | None = None


class CategoryUpdateIn(ApiModel):
    """Only fields that are sent are changed (``parent_id: null`` = main category)."""

    name: str | None = None
    parent_id: int | None = None
    kind: CategoryKind | None = None
    color: str | None = None
    sort_order: int | None = None
    archived: bool | None = None
    #: On a main category this also sets all its subcategories.
    running_cost: bool | None = None
    #: Monthly value replacing the calculated running costs; ``null`` = calculate again.
    #: The yearly value is set along with it.
    running_cost_manual_cents: int | None = Field(
        default=None, ge=-MAX_MANUAL_CENTS, le=MAX_MANUAL_CENTS
    )
    #: The same per year; the monthly value is set along with it. Not both at once.
    running_cost_manual_year_cents: int | None = Field(
        default=None, ge=-MAX_MANUAL_CENTS, le=MAX_MANUAL_CENTS
    )
