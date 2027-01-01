from dataclasses import asdict
from typing import Annotated

from fastapi import APIRouter, File, Form, HTTPException, Request, UploadFile, status
from sqlalchemy import func, select

from localledger.api.deps import SessionDep
from localledger.api.preview_store import PreviewStore
from localledger.api.schemas.finanzblick import (
    FinanzblickCommitIn,
    FinanzblickPreviewOut,
    FinanzblickResultOut,
)
from localledger.api.schemas.imports import (
    ImportBatchOut,
    ImportCommitIn,
    ImportPreviewOut,
    ImportResultOut,
    MonthOut,
)
from localledger.db.models import Transaction
from localledger.services import account_service, finanzblick_service, import_service
from localledger.services.finanzblick_service import CategoryMapping
from localledger.services.import_service import ImportFile

router = APIRouter(prefix="/imports", tags=["imports"])

MAX_FILE_BYTES = 20 * 1024 * 1024


def _store(request: Request) -> PreviewStore:
    store: PreviewStore = request.app.state.preview_store
    return store


async def _read_upload(upload: UploadFile) -> ImportFile:
    data = await upload.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE,
            detail=f"{upload.filename}: Datei ist zu groß.",
        )
    return ImportFile(name=upload.filename or "unbenannt.csv", data=data)


@router.post("/finanzblick/preview")
async def preview_finanzblick(
    request: Request,
    session: SessionDep,
    file: Annotated[UploadFile, File(description="CSV-Export aus Finanzblick")],
    account: Annotated[str | None, Form()] = None,
) -> FinanzblickPreviewOut:
    """Upload a Finanzblick export; lists its accounts and categories."""
    import_file = await _read_upload(file)
    preview = finanzblick_service.preview_import(session, import_file, account)
    preview_id = _store(request).add([import_file])
    return FinanzblickPreviewOut.model_validate(
        {**asdict(preview), "preview_id": preview_id, "can_commit": preview.can_commit}
    )


@router.post("/finanzblick/{preview_id}/commit")
def commit_finanzblick(
    preview_id: str, body: FinanzblickCommitIn, request: Request, session: SessionDep
) -> FinanzblickResultOut:
    """Import one account of a Finanzblick export with the chosen category mapping."""
    files = _store(request).get(preview_id)
    if files is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vorschau nicht gefunden oder abgelaufen. Bitte die Datei erneut auswählen.",
        )
    result = finanzblick_service.commit_import(
        session,
        files[0],
        body.account,
        [CategoryMapping(**mapping.model_dump()) for mapping in body.mappings],
        confirm_account=body.confirm_account,
        account_name=body.account_name,
        update_existing=body.update_existing,
    )
    _store(request).remove(preview_id)
    return FinanzblickResultOut.model_validate(asdict(result))


@router.post("/preview")
async def preview_import(
    request: Request,
    session: SessionDep,
    files: Annotated[list[UploadFile], File(description="Eine oder mehrere CSV-Dateien")],
) -> ImportPreviewOut:
    """Upload files and compute the preview. Nothing is written."""
    import_files = [await _read_upload(upload) for upload in files]
    preview = import_service.preview_import(session, import_files)
    preview_id = _store(request).add(import_files)
    return ImportPreviewOut.model_validate(
        {
            **preview.__dict__,
            "preview_id": preview_id,
            "files": [f.__dict__ for f in preview.files],
            "gaps": [MonthOut(year=y, month=m) for y, m in preview.gaps],
            "possible_duplicates": [d.__dict__ for d in preview.possible_duplicates],
            "can_commit": preview.can_commit,
        }
    )


@router.post("/{preview_id}/commit")
def commit_import(
    preview_id: str, body: ImportCommitIn, request: Request, session: SessionDep
) -> ImportResultOut:
    """Import the files of a preview in one transaction."""
    files = _store(request).get(preview_id)
    if files is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Vorschau nicht gefunden oder abgelaufen. Bitte Dateien erneut auswählen.",
        )
    result = import_service.commit_import(session, files, account_name=body.account_name)
    _store(request).remove(preview_id)
    uncategorized = (
        session.scalar(
            select(func.count(Transaction.id)).where(
                Transaction.id.in_(result.new_transaction_ids),
                Transaction.category_id.is_(None),
            )
        )
        or 0
    )
    return ImportResultOut(
        account_id=result.account_id,
        batch_ids=result.batch_ids,
        new_count=result.new_count,
        uncategorized_count=uncategorized,
    )


@router.delete("/{preview_id}", status_code=status.HTTP_204_NO_CONTENT)
def discard_preview(preview_id: str, request: Request) -> None:
    """Drop the uploaded files of a preview that will not be imported."""
    _store(request).remove(preview_id)


@router.get("")
def import_history(session: SessionDep) -> list[ImportBatchOut]:
    return [ImportBatchOut.model_validate(b) for b in account_service.import_history(session)]
