import json
import re
import urllib.error
import urllib.request
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from localledger import __main__ as entry
from localledger.api.app import create_app
from localledger.api.deps import TOKEN_HEADER
from localledger.api.frontend import TOKEN_PLACEHOLDER
from localledger.config import DEV_PORT_ENV_VAR, DEV_TOKEN_ENV_VAR, FRONTEND_DIR_ENV_VAR
from localledger.db.session import create_session_factory
from localledger.server import BackgroundServer

INDEX = (
    "<!doctype html><html><head>"
    f'<meta name="localledger-token" content="{TOKEN_PLACEHOLDER}" />'
    "</head><body><div id=root></div></body></html>"
)


@pytest.fixture
def frontend(tmp_path: Path) -> Path:
    directory = tmp_path / "dist"
    (directory / "assets").mkdir(parents=True)
    (directory / "index.html").write_text(INDEX, encoding="utf-8")
    (directory / "assets" / "app.js").write_text("console.log('ok')", encoding="utf-8")
    return directory


def token_from(html: str) -> str:
    match = re.search(r'name="localledger-token" content="([^"]+)"', html)
    assert match is not None
    return match.group(1)


def get(url: str, token: str | None = None) -> tuple[int, str]:
    request = urllib.request.Request(url, headers={TOKEN_HEADER: token} if token else {})
    try:
        with urllib.request.urlopen(request, timeout=5) as response:
            return response.status, response.read().decode("utf-8")
    except urllib.error.HTTPError as error:
        return error.code, error.read().decode("utf-8")


def test_index_contains_token_and_is_not_cached(engine: Engine, frontend: Path) -> None:
    app = create_app(
        create_session_factory(engine),
        "s3cret",
        allowed_hosts=["testserver"],
        frontend_dir=frontend,
    )
    with TestClient(app) as client:
        response = client.get("/")
        assert response.status_code == 200
        assert token_from(response.text) == "s3cret"
        assert response.headers["cache-control"] == "no-store"
        # Client-side routes get the page too, assets are files, unknown API paths stay 404.
        assert token_from(client.get("/auswertung").text) == "s3cret"
        assert client.get("/assets/app.js").text == "console.log('ok')"
        assert client.get("/api/gibtsnicht").status_code == 404
        assert client.get("/api").status_code == 404
        # The page needs no token, the API still does.
        assert client.get("/api/accounts").status_code == 401
        assert client.get("/api/accounts", headers={TOKEN_HEADER: "s3cret"}).status_code == 200


def test_index_without_placeholder_is_rejected(engine: Engine, tmp_path: Path) -> None:
    (tmp_path / "index.html").write_text("<html></html>", encoding="utf-8")
    with pytest.raises(RuntimeError, match="Platzhalter"):
        create_app(create_session_factory(engine), "t", frontend_dir=tmp_path)


def test_background_server_on_localhost(engine: Engine) -> None:
    app = create_app(create_session_factory(engine), "t")
    server = BackgroundServer(app)
    server.start()
    try:
        assert server.url == f"http://127.0.0.1:{server.port}/"
        assert get(server.url + "api/accounts", "t") == (200, "[]")
        assert get(server.url + "api/accounts")[0] == 401
    finally:
        server.stop()
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(server.url + "api/accounts", timeout=1)


def test_run_app_serves_frontend_until_window_closes(
    frontend: Path, isolated_data_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv(FRONTEND_DIR_ENV_VAR, str(frontend))
    seen: dict[str, object] = {}

    def fake_window(url: str, debug: bool = False) -> None:
        status, html = get(url)
        token = token_from(html)
        seen["url"] = url
        seen["token"] = token
        seen["page"] = status
        seen["api"] = get(url + "api/categories", token)[0]

    monkeypatch.setattr(entry.window, "open_window", fake_window)

    assert entry.main([]) == 0
    assert str(seen["url"]).startswith("http://127.0.0.1:")
    assert seen["page"] == 200
    assert seen["api"] == 200
    assert seen["token"] != TOKEN_PLACEHOLDER
    assert len(str(seen["token"])) >= 32
    assert (isolated_data_dir / "localledger.sqlite").is_file()
    # Server is stopped after the window closed.
    with pytest.raises(urllib.error.URLError):
        urllib.request.urlopen(str(seen["url"]), timeout=1)


def test_each_start_gets_a_new_token(frontend: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(FRONTEND_DIR_ENV_VAR, str(frontend))
    tokens: list[str] = []
    monkeypatch.setattr(
        entry.window, "open_window", lambda url, debug=False: tokens.append(token_from(get(url)[1]))
    )
    entry.main([])
    entry.main([])
    assert len(set(tokens)) == 2


def test_run_app_without_built_frontend(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(FRONTEND_DIR_ENV_VAR, str(tmp_path / "fehlt"))
    assert entry.main([]) == 1
    assert "pnpm build" in capsys.readouterr().err


def test_dev_mode_uses_fixed_token(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(DEV_TOKEN_ENV_VAR, "mein-dev-token")
    monkeypatch.setenv(DEV_PORT_ENV_VAR, "0")  # any free port in tests
    results: dict[str, object] = {}

    def fake_join(server: BackgroundServer) -> None:
        results["ok"] = get(server.url + "api/accounts", "mein-dev-token")
        results["wrong"] = get(server.url + "api/accounts", "localledger-dev")[0]
        results["docs"] = get(server.url + "api/openapi.json")[0]
        raise KeyboardInterrupt

    monkeypatch.setattr(BackgroundServer, "join", fake_join)
    assert entry.main(["--dev"]) == 0
    assert results["ok"] == (200, "[]")
    assert results["wrong"] == 401
    assert results["docs"] == 200
    assert json.dumps(results)  # all values serializable, i.e. collected


def test_check_succeeds_with_complete_installation(
    frontend: Path,
    isolated_data_dir: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setenv(FRONTEND_DIR_ENV_VAR, str(frontend))
    monkeypatch.setattr(entry.window, "check_backend", lambda: None)

    assert entry.main(["--check"]) == 0
    assert "alles in Ordnung" in capsys.readouterr().out
    assert (isolated_data_dir / "localledger.sqlite").is_file()


def test_check_reports_missing_parts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv(FRONTEND_DIR_ENV_VAR, str(tmp_path / "fehlt"))

    def missing() -> None:
        raise ImportError("no module")

    monkeypatch.setattr(entry.window, "check_backend", missing)

    assert entry.main(["--check"]) == 1
    errors = capsys.readouterr().err
    assert "Frontend fehlt" in errors
    assert "Fenster-Bibliothek" in errors


def test_window_backend_is_importable() -> None:
    # The real backend for this OS (CI runs this on macOS, Windows and Linux).
    entry.window.check_backend()
