from datetime import datetime
from pathlib import Path
from typing import Annotated

from fastapi import APIRouter, File, HTTPException, Request, Response, UploadFile, status
from sqlalchemy import Engine

from localledger.api.backup_target import BackupTarget
from localledger.api.preview_store import PreviewStore
from localledger.api.schemas.backup import BackupInfoOut, BackupOut, RestoreOut
from localledger.services import backup_service

router = APIRouter(prefix="/backup", tags=["backup"])

MAX_BACKUP_BYTES = 500 * 1024 * 1024
BACKUP_MEDIA_TYPE = "application/vnd.sqlite3"


def _engine(request: Request) -> Engine:
    engine: Engine = request.app.state.session_factory.kw["bind"]
    return engine


def _target(request: Request) -> BackupTarget:
    target: BackupTarget | None = request.app.state.backup_target
    if target is None:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Sicherungen sind in dieser Umgebung nicht eingerichtet.",
        )
    return target


@router.get("")
def backup_info(request: Request) -> BackupInfoOut:
    """How backups are saved in this environment."""
    return BackupInfoOut(download=_target(request).download)


@router.get(
    "/download",
    response_class=Response,
    responses={
        200: {"content": {BACKUP_MEDIA_TYPE: {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def download_backup(request: Request) -> Response:
    """The backup as a file for the browser; no copy is kept on the server."""
    name = backup_service.backup_file_name(datetime.now())  # noqa: DTZ005 (local time for the file name)
    return Response(
        backup_service.export_database(_engine(request)),
        media_type=BACKUP_MEDIA_TYPE,
        headers={
            "Content-Disposition": f'attachment; filename="{name}"',
            "Cache-Control": "no-store",
        },
    )


@router.post("")
def create_backup(request: Request) -> BackupOut:
    """Save a backup: via the native save dialog in the app, else into the backup folder."""
    target = _target(request)
    name = backup_service.backup_file_name(datetime.now())  # noqa: DTZ005 (local time for the file name)
    path = target.choose_path(name)
    if path is None:
        return BackupOut(path=None)
    backup_service.write_backup(_engine(request), path)
    return BackupOut(path=str(path))


@router.post("/restore")
async def restore_backup(
    request: Request, file: Annotated[UploadFile, File(description="Sicherungsdatei")]
) -> RestoreOut:
    """Replace all data with a backup. The current data is saved as a file first."""
    data = await file.read(MAX_BACKUP_BYTES + 1)
    if len(data) > MAX_BACKUP_BYTES:
        raise HTTPException(
            status_code=status.HTTP_413_CONTENT_TOO_LARGE, detail="Die Datei ist zu groß."
        )
    result = backup_service.restore_database(
        _engine(request),
        data,
        safety_dir=_target(request).folder,
        now=datetime.now(),  # noqa: DTZ005
    )
    # Pending import previews refer to the old data.
    store: PreviewStore = request.app.state.preview_store
    store.clear()
    return RestoreOut(
        transaction_count=result.transaction_count, safety_copy=str(Path(result.safety_copy))
    )
