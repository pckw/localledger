from datetime import date

from pydantic import Field

from localledger.api.schemas.common import ApiModel
from localledger.api.schemas.imports import RowErrorOut
from localledger.domain.enums import CategoryKind
from localledger.services.finanzblick_service import MappingAction


class AccountRowsOut(ApiModel):
    account: str
    row_count: int
    matches_app_account: bool


class SourceCategoryOut(ApiModel):
    parent: str | None
    name: str
    count: int
    total_cents: int
    suggested_category_id: int | None
    suggested_kind: CategoryKind


class FinanzblickPreviewOut(ApiModel):
    preview_id: str
    accounts: list[AccountRowsOut]
    selected_account: str | None
    app_account_number: str | None
    needs_account_confirmation: bool
    new_count: int
    duplicate_count: int
    other_source_count: int
    split_count: int
    period_start: date | None
    period_end: date | None
    errors: list[RowErrorOut]
    categories: list[SourceCategoryOut]
    problems: list[str]
    can_commit: bool


class CategoryMappingIn(ApiModel):
    parent: str | None
    name: str
    action: MappingAction
    category_id: int | None = None
    new_name: str | None = Field(default=None, max_length=200)
    new_parent: str | None = Field(default=None, max_length=200)
    new_kind: CategoryKind | None = None


class FinanzblickCommitIn(ApiModel):
    account: str
    mappings: list[CategoryMappingIn]
    confirm_account: bool = False
    account_name: str | None = None
    update_existing: bool = True


class FinanzblickResultOut(ApiModel):
    new_count: int
    updated_count: int
    created_categories: int
    uncategorized_count: int
