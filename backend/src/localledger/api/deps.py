"""FastAPI dependencies: database session and session token."""

import secrets
from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, Security, status
from fastapi.security import APIKeyHeader
from sqlalchemy.orm import Session

TOKEN_HEADER = "X-LocalLedger-Token"

_token_header = APIKeyHeader(name=TOKEN_HEADER, auto_error=False)


def require_token(request: Request, token: Annotated[str | None, Security(_token_header)]) -> None:
    """Every API request must carry the random token created at app start.

    This keeps other websites in the user's browser from using the local API.
    """
    expected: str = request.app.state.session_token
    if token is None or not secrets.compare_digest(token.encode(), expected.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED, detail="Sitzungstoken fehlt oder ist falsch."
        )


def get_session(request: Request) -> Iterator[Session]:
    """One session per request; route handlers commit explicitly."""
    with request.app.state.session_factory() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
