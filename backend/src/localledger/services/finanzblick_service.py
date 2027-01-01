"""Import of a Finanzblick export including its categories (ADR 0012).

The preview lists the accounts and categories found in the file; the user maps
every Finanzblick category to an app category, creates a new one or leaves it.
Imported categories count as set by hand. Transactions that are already there
from the bank export are not imported again; they can take over the category.
"""

from collections import Counter, defaultdict
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from enum import StrEnum

from sqlalchemy.orm import Session

from localledger.db.models import Account, Category, ImportBatch, Transaction
from localledger.db.repositories import imports as repo
from localledger.domain.accounts import account_key, same_account
from localledger.domain.category_match import fold_name, suggest_category
from localledger.domain.dedup import compute_fingerprint, decide_occurrences, match_other_source
from localledger.domain.enums import CategoryKind, CategorySource
from localledger.domain.statement import RowError
from localledger.importers.base import ImportFormatError
from localledger.importers.finanzblick import (
    FORMAT_ID,
    FinanzblickExport,
    FinanzblickRow,
    parse_finanzblick,
)
from localledger.importers.registry import decode_export
from localledger.services import categorization_service, category_service
from localledger.services.errors import InvalidRequestError
from localledger.services.import_service import (
    DEFAULT_ACCOUNT_NAME,
    ImportFile,
    ImportRejectedError,
    PlannedRow,
    new_transaction,
    sha256,
    utc_now,
)

#: (parent category, category) as named in Finanzblick.
SourceCategory = tuple[str | None, str]


class MappingAction(StrEnum):
    EXISTING = "existing"
    NEW = "new"
    NONE = "none"


@dataclass(frozen=True)
class CategoryMapping:
    parent: str | None
    name: str
    action: MappingAction
    category_id: int | None = None
    #: For ``new``: name, main category (None = new main category) and the kind
    #: of a main category that has to be created.
    new_name: str | None = None
    new_parent: str | None = None
    new_kind: CategoryKind | None = None


@dataclass(frozen=True)
class AccountRows:
    account: str
    row_count: int
    matches_app_account: bool


@dataclass(frozen=True)
class CategorySummary:
    parent: str | None
    name: str
    count: int
    total_cents: int
    suggested_category_id: int | None
    suggested_kind: CategoryKind


@dataclass
class FinanzblickPreview:
    accounts: list[AccountRows] = field(default_factory=list)
    #: None while the user still has to choose among several accounts.
    selected_account: str | None = None
    app_account_number: str | None = None
    #: The chosen account does not look like the app's account.
    needs_account_confirmation: bool = False
    new_count: int = 0
    duplicate_count: int = 0
    #: Already there from the bank export.
    other_source_count: int = 0
    split_count: int = 0
    period_start: date | None = None
    period_end: date | None = None
    errors: list[RowError] = field(default_factory=list)
    categories: list[CategorySummary] = field(default_factory=list)
    problems: list[str] = field(default_factory=list)

    @property
    def can_commit(self) -> bool:
        return self.selected_account is not None and not self.problems


@dataclass(frozen=True)
class FinanzblickResult:
    new_count: int
    updated_count: int
    created_categories: int
    uncategorized_count: int


@dataclass
class _Plan:
    preview: FinanzblickPreview
    account: Account | None
    new_rows: list[tuple[FinanzblickRow, PlannedRow]] = field(default_factory=list)
    #: Rows that exist from the bank export, with the transaction they correspond to.
    existing: list[tuple[FinanzblickRow, Transaction]] = field(default_factory=list)


def _read(data: bytes) -> FinanzblickExport:
    try:
        return parse_finanzblick(decode_export(data))
    except ImportFormatError as exc:
        raise ImportRejectedError([str(exc)]) from exc


def _key(row: FinanzblickRow) -> SourceCategory | None:
    return None if row.category is None else (row.parent_category, row.category)


def _summaries(session: Session, rows: Sequence[FinanzblickRow]) -> list[CategorySummary]:
    counts: Counter[SourceCategory] = Counter()
    totals: Counter[SourceCategory] = Counter()
    for row in rows:
        if (key := _key(row)) is not None:
            counts[key] += 1
            totals[key] += row.transaction.amount_cents
    infos = [
        (u.category.id, u.category.name, u.category.parent_id)
        for u in category_service.list_categories(session)
        if not u.category.archived
    ]
    return [
        CategorySummary(
            parent=parent,
            name=name,
            count=counts[(parent, name)],
            total_cents=totals[(parent, name)],
            suggested_category_id=suggest_category(parent, name, infos),
            suggested_kind=(
                CategoryKind.INCOME if totals[(parent, name)] > 0 else CategoryKind.EXPENSE
            ),
        )
        for parent, name in sorted(counts, key=lambda k: (fold_name(k[0] or ""), fold_name(k[1])))
    ]


def _plan(session: Session, data: bytes, account_choice: str | None) -> _Plan:
    export = _read(data)
    accounts = repo.list_accounts(session)
    account = accounts[0] if len(accounts) == 1 else None
    preview = FinanzblickPreview(errors=list(export.errors))
    plan = _Plan(preview=preview, account=account)
    if len(accounts) > 1:
        preview.problems.append(
            "Es sind mehrere Konten vorhanden; das MVP unterstützt genau ein Konto."
        )
        return plan

    row_counts = Counter(row.account for row in export.rows)
    preview.accounts = [
        AccountRows(
            account=name,
            row_count=count,
            matches_app_account=account is not None and same_account(name, account.account_number),
        )
        for name, count in row_counts.most_common()
    ]
    preview.app_account_number = account.account_number if account else None
    if not export.rows:
        preview.problems.append("Die Datei enthält keine lesbaren Umsätze.")
        return plan
    if account_choice is not None:
        if account_choice not in row_counts:
            preview.problems.append(f"Das Konto {account_choice} kommt in der Datei nicht vor.")
            return plan
        preview.selected_account = account_choice
    else:
        matching = [a.account for a in preview.accounts if a.matches_app_account]
        if len(matching) == 1:
            preview.selected_account = matching[0]
        elif len(row_counts) == 1:
            preview.selected_account = preview.accounts[0].account
        else:
            return plan

    selected = preview.selected_account
    preview.needs_account_confirmation = account is not None and not same_account(
        selected, account.account_number
    )
    rows = [row for row in export.rows if row.account == selected]
    number = account.account_number if account else account_key(selected)
    fingerprints = [
        compute_fingerprint(
            number,
            row.transaction.booking_date,
            row.transaction.amount_cents,
            row.transaction.counterparty,
            row.transaction.booking_text,
            row.transaction.purpose,
        )
        for row in rows
    ]
    known = repo.fingerprint_counts(session, account.id) if account else {}
    unknown = [
        (row, PlannedRow(row.transaction, d.fingerprint, d.occurrence))
        for row, d in zip(rows, decide_occurrences(fingerprints, known), strict=True)
        if d.is_new
    ]
    preview.duplicate_count = len(rows) - len(unknown)

    candidates: dict[tuple[date, int], list[Transaction]] = defaultdict(list)
    if account is not None:
        for existing in repo.other_source_transactions(session, account.id, FORMAT_ID):
            candidates[(existing.booking_date, existing.amount_cents)].append(existing)
    keys = [(row.transaction.booking_date, row.transaction.amount_cents) for row, _ in unknown]
    matched = match_other_source(keys, Counter({k: len(v) for k, v in candidates.items()}))
    for (row, planned), key, found in zip(unknown, keys, matched, strict=True):
        if not found:
            plan.new_rows.append((row, planned))
            continue
        # Prefer the transaction with the same counterparty.
        pool = candidates[key]
        name = fold_name(row.transaction.counterparty or "")
        index = next((i for i, t in enumerate(pool) if fold_name(t.counterparty) == name), 0)
        plan.existing.append((row, pool.pop(index)))

    preview.new_count = len(plan.new_rows)
    preview.other_source_count = len(plan.existing)
    preview.split_count = sum(row.is_split for row in rows)
    dates = [row.transaction.booking_date for row in rows]
    preview.period_start, preview.period_end = min(dates), max(dates)
    preview.categories = _summaries(session, rows)
    return plan


def preview_import(session: Session, file: ImportFile, account: str | None) -> FinanzblickPreview:
    """Compute what an import would do. Writes nothing."""
    return _plan(session, file.data, account).preview


def _find_child(session: Session, name: str, parent_id: int | None) -> Category | None:
    for usage in category_service.list_categories(session):
        category = usage.category
        if category.parent_id == parent_id and fold_name(category.name) == fold_name(name):
            return category
    return None


def _resolve(
    session: Session, mapping: CategoryMapping, default_kind: CategoryKind, created: list[int]
) -> int | None:
    """The app category id for one mapping; creates categories for ``new``."""
    if mapping.action is MappingAction.NONE:
        return None
    if mapping.action is MappingAction.EXISTING:
        if mapping.category_id is None:
            raise InvalidRequestError(f"Für „{mapping.name}“ fehlt die Zielkategorie.")
        return category_service.get_category(session, mapping.category_id).id

    name = (mapping.new_name or mapping.name).strip()
    kind = mapping.new_kind or default_kind

    def get_or_create(wanted: str, parent_id: int | None) -> Category:
        category = _find_child(session, wanted, parent_id)
        if category is None:
            category = category_service.create_category(
                session, wanted, parent_id=parent_id, kind=None if parent_id else kind
            )
            created.append(category.id)
        return category

    parent_name = (mapping.new_parent or "").strip()
    if not parent_name or fold_name(parent_name) == fold_name(name):
        return get_or_create(name, None).id
    return get_or_create(name, get_or_create(parent_name, None).id).id


def commit_import(
    session: Session,
    file: ImportFile,
    account: str,
    mappings: Sequence[CategoryMapping],
    *,
    confirm_account: bool = False,
    account_name: str | None = None,
    update_existing: bool = True,
    now: Callable[[], datetime] = utc_now,
) -> FinanzblickResult:
    """Import the rows of one account in one database transaction."""
    try:
        plan = _plan(session, file.data, account)
        preview = plan.preview
        if not preview.can_commit:
            raise ImportRejectedError(preview.problems)
        if preview.needs_account_confirmation and not confirm_account:
            raise ImportRejectedError(
                [f"Bitte bestätige, dass {account} das Konto aus der App ist."]
            )

        by_source: Mapping[SourceCategory, CategoryMapping] = {
            (m.parent, m.name): m for m in mappings
        }
        missing = [s.name for s in preview.categories if (s.parent, s.name) not in by_source]
        if missing:
            raise ImportRejectedError(["Ohne Zuordnung: " + ", ".join(missing)])
        created: list[int] = []
        targets: dict[SourceCategory, int | None] = {
            (s.parent, s.name): _resolve(
                session, by_source[(s.parent, s.name)], s.suggested_kind, created
            )
            for s in preview.categories
        }

        def target_of(row: FinanzblickRow) -> int | None:
            key = _key(row)
            return None if key is None else targets[key]

        app_account = plan.account
        if app_account is None:
            app_account = Account(
                account_number=account_key(account),
                name=(account_name or "").strip() or DEFAULT_ACCOUNT_NAME,
                currency="EUR",
                import_format=FORMAT_ID,
            )
            session.add(app_account)

        batch = ImportBatch(
            account=app_account,
            file_name=file.name,
            file_sha256=sha256(file.data),
            format_id=FORMAT_ID,
            imported_at=now(),
            rows_total=preview.new_count
            + preview.duplicate_count
            + preview.other_source_count
            + len(preview.errors),
            rows_new=preview.new_count,
            rows_duplicate=preview.duplicate_count + preview.other_source_count,
        )
        session.add(batch)

        transactions: list[Transaction] = []
        for row, planned in plan.new_rows:
            transaction = new_transaction(app_account, batch, planned)
            transaction.note = row.note
            if (category_id := target_of(row)) is not None:
                transaction.category_id = category_id
                transaction.category_source = CategorySource.MANUAL
            session.add(transaction)
            transactions.append(transaction)

        updated = 0
        if update_existing:
            for row, existing in plan.existing:
                category_id = target_of(row)
                if category_id is None or existing.category_source is CategorySource.MANUAL:
                    continue
                if existing.split_parts:  # The categories of its parts were set by hand.
                    continue
                existing.category_id = category_id
                existing.category_source = CategorySource.MANUAL
                existing.rule_id = None
                existing.note = existing.note or row.note
                updated += 1

        session.flush()
        open_ids = [t.id for t in transactions if t.category_id is None]
        categorization_service.categorize(session, transaction_ids=open_ids)
        result = FinanzblickResult(
            new_count=len(transactions),
            updated_count=updated,
            created_categories=len(created),
            uncategorized_count=sum(t.category_id is None for t in transactions),
        )
        session.commit()
    except BaseException:
        session.rollback()
        raise
    return result
