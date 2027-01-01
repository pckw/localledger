"""Serve the built frontend and hand over the session token (ADR 0008)."""

from pathlib import Path

from fastapi import FastAPI, HTTPException, status
from fastapi.responses import HTMLResponse
from fastapi.staticfiles import StaticFiles

TOKEN_PLACEHOLDER = "__LOCALLEDGER_TOKEN__"


def _render_index(index_file: Path, session_token: str) -> str:
    html = index_file.read_text(encoding="utf-8")
    if TOKEN_PLACEHOLDER not in html:
        raise RuntimeError(f"Platzhalter {TOKEN_PLACEHOLDER} fehlt in {index_file}.")
    return html.replace(TOKEN_PLACEHOLDER, session_token)


def register_frontend(app: FastAPI, frontend_dir: Path, session_token: str) -> None:
    """Serve ``index.html`` (with token) for all non-API paths and ``assets/`` as files."""
    index_html = _render_index(frontend_dir / "index.html", session_token)
    no_store = {"Cache-Control": "no-store"}

    assets = frontend_dir / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/", include_in_schema=False)
    def index() -> HTMLResponse:
        return HTMLResponse(index_html, headers=no_store)

    @app.get("/{path:path}", include_in_schema=False)
    def spa_fallback(path: str) -> HTMLResponse:
        # Unknown API paths stay 404 instead of returning the page.
        if path == "api" or path.startswith("api/"):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Not Found")
        return HTMLResponse(index_html, headers=no_store)
