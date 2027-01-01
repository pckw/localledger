"""Map service errors to HTTP responses."""

from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from localledger.domain.rules import RuleValidationError
from localledger.services.errors import ConflictError, InvalidRequestError, NotFoundError
from localledger.services.import_service import ImportRejectedError


def _error(status_code: int, detail: str, problems: list[str] | None = None) -> JSONResponse:
    return JSONResponse(
        status_code=status_code, content={"detail": detail, "problems": problems or []}
    )


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(NotFoundError)
    async def not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return _error(status.HTTP_404_NOT_FOUND, str(exc))

    @app.exception_handler(ConflictError)
    async def conflict(_: Request, exc: ConflictError) -> JSONResponse:
        return _error(status.HTTP_409_CONFLICT, str(exc))

    @app.exception_handler(InvalidRequestError)
    async def invalid(_: Request, exc: InvalidRequestError) -> JSONResponse:
        return _error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))

    @app.exception_handler(RuleValidationError)
    async def invalid_rule(_: Request, exc: RuleValidationError) -> JSONResponse:
        return _error(status.HTTP_422_UNPROCESSABLE_CONTENT, str(exc))

    @app.exception_handler(ImportRejectedError)
    async def rejected(_: Request, exc: ImportRejectedError) -> JSONResponse:
        return _error(
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "Der Import wurde abgelehnt.",
            exc.problems,
        )
