import stat
import sys
import urllib.request
from pathlib import Path

import pytest
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from localledger import __main__ as entry
from localledger.api.deps import TOKEN_HEADER
from localledger.api.frontend import TOKEN_PLACEHOLDER
from localledger.config import FRONTEND_DIR_ENV_VAR, SERVER_PORT_ENV_VAR
from localledger.server import BackgroundServer, bind_socket, make_server
from localledger.services.password_service import (
    hash_password,
    load_password_hash,
    save_password,
    verify_password,
)

PASSWORD = "ein langes Pässwort"


@pytest.fixture
def frontend(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    (tmp_path / "index.html").write_text(TOKEN_PLACEHOLDER, encoding="utf-8")
    monkeypatch.setenv(FRONTEND_DIR_ENV_VAR, str(tmp_path))


def answer(monkeypatch: pytest.MonkeyPatch, *answers: str) -> None:
    remaining = iter(answers)
    monkeypatch.setattr(entry.getpass, "getpass", lambda _prompt: next(remaining))


def test_password_hash() -> None:
    stored = hash_password(PASSWORD)
    assert PASSWORD not in stored
    assert stored != hash_password(PASSWORD)  # salted
    assert verify_password(PASSWORD, stored)
    assert not verify_password("falsch", stored)


def test_password_file_is_private(tmp_path: Path) -> None:
    path = tmp_path / "neu" / "passwort"
    assert load_password_hash(path) is None
    save_password(path, "erstes-passwort")
    save_password(path, PASSWORD)
    stored = load_password_hash(path)
    assert stored is not None
    assert verify_password(PASSWORD, stored)
    if sys.platform != "win32":
        assert stat.S_IMODE(path.stat().st_mode) == 0o600


def test_set_password(
    isolated_data_dir: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    answer(monkeypatch, "kurz")
    assert entry.main(["--set-password"]) == 1
    answer(monkeypatch, PASSWORD, "anderes Passwort")
    assert entry.main(["--set-password"]) == 1
    assert not (isolated_data_dir / "server-passwort").exists()
    answer(monkeypatch, PASSWORD, PASSWORD)
    assert entry.main(["--set-password"]) == 0
    assert PASSWORD not in capsys.readouterr().out


@pytest.mark.usefixtures("frontend")
def test_server_does_not_start_without_password(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setattr(entry, "serve_lan", lambda app, port: pytest.fail("started"))
    assert entry.main(["--serve"]) == 1
    assert "--set-password" in capsys.readouterr().err


@pytest.mark.usefixtures("frontend")
def test_server_requires_login(isolated_data_dir: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    save_password(isolated_data_dir / "server-passwort", PASSWORD)
    monkeypatch.setenv(SERVER_PORT_ENV_VAR, "8099")
    seen: dict[str, object] = {}

    def fake_serve(app: FastAPI, port: int) -> None:
        client = TestClient(app, base_url="http://localhost", client=("192.168.1.2", 1))
        seen["port"] = port
        seen["before"] = client.get("/", follow_redirects=False).status_code
        page = client.post("/anmelden", data={"password": PASSWORD})
        seen["after"] = page.url.path
        # The page of the test frontend consists of the session token only.
        info = client.get("/api/backup", headers={TOKEN_HEADER: page.text})
        seen["backup"] = info.json()

    monkeypatch.setattr(entry, "serve_lan", fake_serve)
    assert entry.main(["--serve"]) == 0
    assert seen == {"port": 8099, "before": 303, "after": "/", "backup": {"download": True}}


def test_desktop_mode_stays_local() -> None:
    sock = bind_socket()
    try:
        assert sock.getsockname()[0] == "127.0.0.1"
    finally:
        sock.close()


def test_forwarded_client_address_from_local_proxy() -> None:
    app = FastAPI()

    @app.get("/")
    def client_address(request: Request) -> str:
        return request.client.host if request.client else ""

    server = BackgroundServer(app)
    server.start()
    try:
        request = urllib.request.Request(server.url, headers={"X-Forwarded-For": "192.168.1.7"})
        with urllib.request.urlopen(request, timeout=5) as response:
            assert response.read() == b'"192.168.1.7"'
    finally:
        server.stop()
    assert make_server(app).config.forwarded_allow_ips == "127.0.0.1"
