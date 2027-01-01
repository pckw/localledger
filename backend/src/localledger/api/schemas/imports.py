from datetime import date, datetime

from localledger.api.schemas.common import ApiModel


class RowErrorOut(ApiModel):
    line_number: int
    message: str


class FilePreviewOut(ApiModel):
    file_name: str
    file_sha256: str
    format_id: str | None
    account_number: str | None
    exported_at: datetime | None
    balance_cents: int | None
    balance_date: date | None
    rows_total: int
    new_count: int
    duplicate_count: int
    pending_skipped: int
    other_source_count: int
    errors: list[RowErrorOut]
    period_start: date | None
    period_end: date | None
    already_imported: bool
    duplicate_in_run: bool
    fatal_error: str | None


class PossibleDuplicateOut(ApiModel):
    file_name: str
    line_number: int
    booking_date: date
    amount_cents: int
    counterparty: str | None
    existing_booking_date: date
    existing_purpose: str


class MonthOut(ApiModel):
    year: int
    month: int


class ImportPreviewOut(ApiModel):
    preview_id: str
    files: list[FilePreviewOut]
    account_number: str | None
    account_exists: bool
    new_count: int
    duplicate_count: int
    pending_skipped: int
    error_count: int
    period_start: date | None
    period_end: date | None
    gaps: list[MonthOut]
    possible_duplicates: list[PossibleDuplicateOut]
    problems: list[str]
    can_commit: bool


class ImportCommitIn(ApiModel):
    #: Name of the account on the first import (default "Girokonto").
    account_name: str | None = None


class ImportResultOut(ApiModel):
    account_id: int
    batch_ids: list[int]
    new_count: int
    #: Transactions of this import that are still uncategorized.
    uncategorized_count: int


class ImportBatchOut(ApiModel):
    id: int
    account_id: int
    file_name: str
    exported_at: datetime | None
    imported_at: datetime
    balance_cents: int | None
    balance_date: date | None
    rows_total: int
    rows_new: int
    rows_duplicate: int
    rows_pending_skipped: int
