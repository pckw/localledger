"""FastAPI application factory.

Security (ADR 0004): the server binds to 127.0.0.1 only (AP7), every request
needs the session token, the Host header must be a local name (protects
against DNS rebinding) and there is no CORS configuration. The server mode
(ADR 0013) replaces the local-only rules with ``lan_access``.
"""

from collections.abc import Sequence
from pathlib import Path

from fastapi import Depends, FastAPI
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from sqlalchemy.orm import Session, sessionmaker

from localledger import __version__
from localledger.api.backup_target import BackupTarget
from localledger.api.deps import require_token
from localledger.api.errors import register_error_handlers
from localledger.api.frontend import register_frontend
from localledger.api.lan_access import LanAccess, register_lan_access
from localledger.api.preview_store import PreviewStore
from localledger.api.routers import (
    accounts,
    backup,
    categories,
    imports,
    reports,
    rules,
    transactions,
)
from localledger.api.schemas.common import ErrorResponse

LOCAL_HOSTS = ("127.0.0.1", "localhost")

_ERROR_RESPONSES: dict[int | str, dict[str, object]] = {
    401: {"model": ErrorResponse},
    404: {"model": ErrorResponse},
    409: {"model": ErrorResponse},
}


def create_app(
    session_factory: sessionmaker[Session],
    session_token: str,
    allowed_hosts: Sequence[str] = LOCAL_HOSTS,
    enable_docs: bool = False,
    frontend_dir: Path | None = None,
    backup_target: BackupTarget | None = None,
    lan_access: LanAccess | None = None,
) -> FastAPI:
    """Build the app. With ``frontend_dir`` the built frontend is served too.

    With ``lan_access`` (server mode) a login is required and the host check
    of ``lan_access`` is used instead of ``allowed_hosts``.
    """
    app = FastAPI(
        title="LocalLedger",
        version=__version__,
        docs_url="/api/docs" if enable_docs else None,
        redoc_url=None,
        openapi_url="/api/openapi.json" if enable_docs else None,
    )
    app.state.session_factory = session_factory
    app.state.session_token = session_token
    app.state.preview_store = PreviewStore()
    app.state.backup_target = backup_target
    if lan_access is None:
        app.add_middleware(TrustedHostMiddleware, allowed_hosts=list(allowed_hosts))
    else:
        register_lan_access(app, lan_access)
    register_error_handlers(app)

    for router in (
        imports.router,
        accounts.router,
        transactions.router,
        categories.router,
        rules.router,
        reports.router,
        backup.router,
    ):
        app.include_router(
            router,
            prefix="/api",
            dependencies=[Depends(require_token)],
            responses=_ERROR_RESPONSES,
        )
    # Registered last: the frontend catches all paths not handled above.
    if frontend_dir is not None:
        register_frontend(app, frontend_dir, session_token)
    return app
