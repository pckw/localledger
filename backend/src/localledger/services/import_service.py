"""Import of bank exports: preview and commit (concept chapter 5).

Several files can be imported in one run (initial import of two years).
Files are processed in the given order; duplicates are detected against the
database and against files processed earlier in the same run.
"""

import hashlib
from collections import Counter, defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

from sqlalchemy.orm import Session

from localledger.db.models import Account, ImportBatch, Transaction
from localledger.db.repositories import imports as repo
from localledger.domain.accounts import account_key, same_account
from localledger.domain.dedup import (
    POSSIBLE_DUPLICATE_DAYS,
    compute_fingerprint,
    decide_occurrences,
    is_possible_duplicate,
    match_other_source,
)
from localledger.domain.enums import CategorySource
from localledger.domain.normalize import normalize_text
from localledger.domain.periods import find_month_gaps
from localledger.domain.statement import ParsedStatement, ParsedTransaction, RowError
from localledger.importers.base import ImportFormatError
from localledger.importers.registry import parse_export
from localledger.services import categorization_service

DEFAULT_ACCOUNT_NAME = "Girokonto"


@dataclass(frozen=True)
class ImportFile:
    name: str
    data: bytes


@dataclass(frozen=True)
class PossibleDuplicate:
    """A new row that looks like an already known one with changed text."""

    file_name: str
    line_number: int
    booking_date: date
    amount_cents: int
    counterparty: str | None
    existing_booking_date: date
    existing_purpose: str


@dataclass
class FilePreview:
    file_name: str
    file_sha256: str
    format_id: str | None = None
    account_number: str | None = None
    exported_at: datetime | None = None
    balance_cents: int | None = None
    balance_date: date | None = None
    rows_total: int = 0
    new_count: int = 0
    duplicate_count: int = 0
    pending_skipped: int = 0
    #: Rows that already exist from another source, e.g. Finanzblick (ADR 0012).
    other_source_count: int = 0
    errors: list[RowError] = field(default_factory=list)
    period_start: date | None = None
    period_end: date | None = None
    #: Same file content was imported before (all rows will be duplicates).
    already_imported: bool = False
    #: Same file content appears twice in this run.
    duplicate_in_run: bool = False
    #: The file cannot be read at all (unknown format, encoding, ...).
    fatal_error: str | None = None


@dataclass
class ImportPreview:
    files: list[FilePreview]
    account_number: str | None
    account_exists: bool
    new_count: int
    duplicate_count: int
    pending_skipped: int
    error_count: int
    period_start: date | None
    period_end: date | None
    #: (year, month) without any transaction between first and last month.
    gaps: list[tuple[int, int]]
    possible_duplicates: list[PossibleDuplicate]
    #: Reasons that block the import (wrong account, unreadable file, ...).
    problems: list[str]

    @property
    def can_commit(self) -> bool:
        return bool(self.files) and not self.problems


@dataclass(frozen=True)
class ImportResult:
    account_id: int
    batch_ids: list[int]
    new_transaction_ids: list[int]

    @property
    def new_count(self) -> int:
        return len(self.new_transaction_ids)


class ImportRejectedError(Exception):
    def __init__(self, problems: Sequence[str]) -> None:
        super().__init__("; ".join(problems))
        self.problems = list(problems)


@dataclass(frozen=True)
class PlannedRow:
    parsed: ParsedTransaction
    fingerprint: str
    occurrence: int


@dataclass
class _PlannedFile:
    preview: FilePreview
    statement: ParsedStatement | None = None
    new_rows: list[PlannedRow] = field(default_factory=list)


@dataclass
class _Plan:
    preview: ImportPreview
    account: Account | None
    files: list[_PlannedFile]


def utc_now() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _parse_files(files: Sequence[ImportFile]) -> list[_PlannedFile]:
    planned: list[_PlannedFile] = []
    for import_file in files:
        preview = FilePreview(file_name=import_file.name, file_sha256=sha256(import_file.data))
        try:
            statement = parse_export(import_file.data)
        except ImportFormatError as exc:
            preview.fatal_error = str(exc)
            planned.append(_PlannedFile(preview=preview))
            continue
        preview.format_id = statement.format_id
        preview.account_number = statement.account_number
        preview.exported_at = statement.exported_at
        preview.balance_cents = statement.balance_cents
        preview.balance_date = statement.balance_date
        preview.pending_skipped = statement.pending_skipped
        preview.errors = list(statement.errors)
        preview.rows_total = (
            len(statement.transactions) + statement.pending_skipped + len(statement.errors)
        )
        dates = [t.booking_date for t in statement.transactions]
        preview.period_start = min(dates, default=None)
        preview.period_end = max(dates, default=None)
        planned.append(_PlannedFile(preview=preview, statement=statement))
    return planned


def _account_problems(
    planned: list[_PlannedFile], accounts: list[Account]
) -> tuple[str | None, list[str]]:
    """Determine the target account number; one account only in the MVP."""
    problems = [
        f"{p.preview.file_name}: {p.preview.fatal_error}" for p in planned if p.preview.fatal_error
    ]
    if len(accounts) > 1:
        problems.append("Es sind mehrere Konten vorhanden; das MVP unterstützt genau ein Konto.")
        return None, problems

    file_numbers = [
        (p.preview.file_name, p.statement.account_number) for p in planned if p.statement
    ]
    if accounts:
        expected = accounts[0].account_number
        for file_name, number in file_numbers:
            if not same_account(number, expected):
                problems.append(
                    f"{file_name}: Die Datei gehört zu Konto {number}, "
                    f"in der App ist Konto {expected} eingerichtet."
                )
        return expected, problems

    distinct = sorted({account_key(number) for _, number in file_numbers})
    if len(distinct) > 1:
        problems.append(
            "Die Dateien gehören zu verschiedenen Konten ("
            + ", ".join(distinct)
            + "); das MVP unterstützt genau ein Konto."
        )
        return None, problems
    return (distinct[0] if distinct else None), problems


def _plan(session: Session, files: Sequence[ImportFile]) -> _Plan:
    accounts = repo.list_accounts(session)
    planned = _parse_files(files)
    account_number, problems = _account_problems(planned, accounts)
    account = accounts[0] if len(accounts) == 1 else None

    known_counts: dict[str, int] = {}
    known_hashes: set[str] = set()
    db_dates: list[date] = []
    if account is not None:
        known_counts = repo.fingerprint_counts(session, account.id)
        known_hashes = repo.imported_file_hashes(session, account.id)
        db_dates = repo.booking_dates(session, account.id)

    other_sources: dict[str, Counter[tuple[date, int]]] = {}

    run_hashes: set[str] = set()
    for item in planned:
        preview = item.preview
        preview.already_imported = preview.file_sha256 in known_hashes
        preview.duplicate_in_run = preview.file_sha256 in run_hashes
        run_hashes.add(preview.file_sha256)
        if item.statement is None:
            continue
        rows = item.statement.transactions
        fingerprints = [
            compute_fingerprint(
                item.statement.account_number,
                row.booking_date,
                row.amount_cents,
                row.counterparty,
                row.booking_text,
                row.purpose,
            )
            for row in rows
        ]
        decisions = decide_occurrences(fingerprints, known_counts)
        unknown = [
            PlannedRow(parsed=row, fingerprint=d.fingerprint, occurrence=d.occurrence)
            for row, d in zip(rows, decisions, strict=True)
            if d.is_new
        ]
        others = other_sources.get(item.statement.format_id)
        if others is None:
            others = (
                repo.other_source_keys(session, account.id, item.statement.format_id)
                if account is not None
                else Counter()
            )
            other_sources[item.statement.format_id] = others
        matched = match_other_source(
            [(row.parsed.booking_date, row.parsed.amount_cents) for row in unknown], others
        )
        item.new_rows = [row for row, found in zip(unknown, matched, strict=True) if not found]
        preview.other_source_count = sum(matched)
        preview.new_count = len(item.new_rows)
        preview.duplicate_count = len(rows) - preview.new_count - preview.other_source_count
        for fingerprint, count in Counter(fingerprints).items():
            known_counts[fingerprint] = max(known_counts.get(fingerprint, 0), count)

    possible_duplicates = _possible_duplicates(session, account, planned)

    file_dates = [
        row.booking_date
        for item in planned
        if item.statement
        for row in item.statement.transactions
    ]
    previews = [item.preview for item in planned]
    import_preview = ImportPreview(
        files=previews,
        account_number=account_number,
        account_exists=account is not None,
        new_count=sum(p.new_count for p in previews),
        duplicate_count=sum(p.duplicate_count for p in previews),
        pending_skipped=sum(p.pending_skipped for p in previews),
        error_count=sum(len(p.errors) for p in previews),
        period_start=min(file_dates, default=None),
        period_end=max(file_dates, default=None),
        gaps=find_month_gaps([*db_dates, *file_dates]),
        possible_duplicates=possible_duplicates,
        problems=problems if files else ["Keine Datei ausgewählt."],
    )
    return _Plan(preview=import_preview, account=account, files=planned)


def _possible_duplicates(
    session: Session, account: Account | None, planned: list[_PlannedFile]
) -> list[PossibleDuplicate]:
    """New rows resembling known rows (DB or earlier files) with another fingerprint."""
    new_rows = [(item.preview.file_name, row) for item in planned for row in item.new_rows]
    if not new_rows:
        return []

    # Candidates by amount: (booking_date, counterparty, purpose, fingerprint, source file index).
    candidates: dict[int, list[tuple[date, str | None, str, str, int]]] = defaultdict(list)
    margin = timedelta(days=POSSIBLE_DUPLICATE_DAYS)
    if account is not None:
        start = min(row.parsed.booking_date for _, row in new_rows) - margin
        end = max(row.parsed.booking_date for _, row in new_rows) + margin
        for existing in repo.transactions_between(session, account.id, start, end):
            candidates[existing.amount_cents].append(
                (
                    existing.booking_date,
                    existing.counterparty,
                    existing.purpose,
                    existing.fingerprint,
                    -1,
                )
            )

    result: list[PossibleDuplicate] = []
    for index, item in enumerate(planned):
        for row in item.new_rows:
            parsed = row.parsed
            for other_date, other_cp, other_purpose, other_fp, source in candidates[
                parsed.amount_cents
            ]:
                if other_fp == row.fingerprint or source == index:
                    continue
                if is_possible_duplicate(
                    parsed.booking_date,
                    parsed.amount_cents,
                    parsed.counterparty,
                    other_date,
                    parsed.amount_cents,
                    other_cp,
                ):
                    result.append(
                        PossibleDuplicate(
                            file_name=item.preview.file_name,
                            line_number=parsed.line_number,
                            booking_date=parsed.booking_date,
                            amount_cents=parsed.amount_cents,
                            counterparty=parsed.counterparty,
                            existing_booking_date=other_date,
                            existing_purpose=other_purpose,
                        )
                    )
                    break
        # Rows of this file become candidates for later files of the run.
        for row in item.new_rows:
            candidates[row.parsed.amount_cents].append(
                (
                    row.parsed.booking_date,
                    row.parsed.counterparty,
                    row.parsed.purpose or "",
                    row.fingerprint,
                    index,
                )
            )
    return result


def preview_import(session: Session, files: Sequence[ImportFile]) -> ImportPreview:
    """Compute what an import would do. Writes nothing."""
    return _plan(session, files).preview


def new_transaction(account: Account, batch: ImportBatch, row: PlannedRow) -> Transaction:
    parsed = row.parsed
    return Transaction(
        account=account,
        import_batch=batch,
        booking_date=parsed.booking_date,
        value_date=parsed.value_date,
        counterparty=parsed.counterparty or "",
        counterparty_iban=parsed.counterparty_iban,
        counterparty_bic=parsed.counterparty_bic,
        booking_text=parsed.booking_text or "",
        purpose=parsed.purpose or "",
        purpose_normalized=normalize_text(parsed.purpose),
        amount_cents=parsed.amount_cents,
        currency=parsed.currency,
        bank_tags=parsed.bank_tags,
        bank_split=parsed.bank_split,
        fingerprint=row.fingerprint,
        occurrence=row.occurrence,
        category_id=None,
        category_source=CategorySource.NONE,
        raw=dict(parsed.raw),
    )


def commit_import(
    session: Session,
    files: Sequence[ImportFile],
    account_name: str | None = None,
    now: Callable[[], datetime] = utc_now,
) -> ImportResult:
    """Import ``files`` in one database transaction.

    The plan is recomputed here, so a stale preview cannot cause duplicates.
    On the first import the account is created (``account_name`` or
    "Girokonto"). New transactions are categorized automatically.
    Raises ``ImportRejectedError`` if the preview has problems.
    """
    try:
        plan = _plan(session, files)
        if not plan.preview.can_commit:
            raise ImportRejectedError(plan.preview.problems)

        account = plan.account
        if account is None:
            first = next(item.statement for item in plan.files if item.statement)
            account = Account(
                account_number=first.account_number,
                name=(account_name or "").strip() or DEFAULT_ACCOUNT_NAME,
                holder=first.holder,
                currency="EUR",
                import_format=first.format_id,
            )
            session.add(account)

        imported_at = now()
        batches: list[ImportBatch] = []
        transactions: list[Transaction] = []
        for item in plan.files:
            preview = item.preview
            batch = ImportBatch(
                account=account,
                file_name=preview.file_name,
                file_sha256=preview.file_sha256,
                format_id=preview.format_id or "",
                exported_at=preview.exported_at,
                imported_at=imported_at,
                balance_cents=preview.balance_cents,
                balance_date=preview.balance_date,
                rows_total=preview.rows_total,
                rows_new=preview.new_count,
                rows_duplicate=preview.duplicate_count,
                rows_pending_skipped=preview.pending_skipped,
            )
            session.add(batch)
            batches.append(batch)
            for row in item.new_rows:
                transaction = new_transaction(account, batch, row)
                session.add(transaction)
                transactions.append(transaction)

        session.flush()
        new_ids = [t.id for t in transactions]
        categorization_service.categorize(session, transaction_ids=new_ids)
        result = ImportResult(
            account_id=account.id,
            batch_ids=[batch.id for batch in batches],
            new_transaction_ids=new_ids,
        )
        session.commit()
    except BaseException:
        session.rollback()
        raise
    return result
