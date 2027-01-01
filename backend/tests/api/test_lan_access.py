from pathlib import Path

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from localledger.api.app import create_app
from localledger.api.deps import TOKEN_HEADER
from localledger.api.frontend import TOKEN_PLACEHOLDER
from localledger.api.lan_access import (
    LOCK_SECONDS,
    MAX_FAILED_LOGINS,
    SESSION_COOKIE,
    SESSION_SECONDS,
    LanAccess,
    LoginLimiter,
    SessionStore,
    home_host_names,
    is_home_address,
)
from localledger.db.session import create_session_factory
from localledger.services.password_service import hash_password

PASSWORD = "richtiges-passwort"
HOME_CLIENT = ("192.168.178.20", 50000)
BASE_URL = "http://raspberrypi:8080"


@pytest.fixture
def app(engine: Engine, tmp_path: Path) -> FastAPI:
    (tmp_path / "assets").mkdir()
    (tmp_path / "assets" / "app.js").write_text("ok", encoding="utf-8")
    (tmp_path / "index.html").write_text(TOKEN_PLACEHOLDER, encoding="utf-8")
    return create_app(
        create_session_factory(engine),
        "s3cret",
        frontend_dir=tmp_path,
        lan_access=LanAccess(hash_password(PASSWORD), home_host_names("raspberrypi")),
    )


def browser(
    app: FastAPI, client: tuple[str, int] = HOME_CLIENT, base_url: str = BASE_URL
) -> TestClient:
    return TestClient(app, base_url=base_url, client=client, follow_redirects=False)


def test_nothing_is_served_without_login(app: FastAPI) -> None:
    client = browser(app)
    for path in ("/", "/auswertung", "/assets/app.js"):
        response = client.get(path)
        assert response.status_code == 303
        assert response.headers["location"] == "/anmelden"
        assert "s3cret" not in response.text
    # Not even the correct session token replaces the login.
    assert client.get("/api/accounts", headers={TOKEN_HEADER: "s3cret"}).status_code == 401
    assert client.post("/api/rules/apply", headers={TOKEN_HEADER: "s3cret"}).status_code == 401
    assert client.get("/api/backup/download", headers={TOKEN_HEADER: "s3cret"}).status_code == 401


def test_login_gives_access(app: FastAPI) -> None:
    client = browser(app)
    assert "Passwort" in client.get("/anmelden").text
    response = client.post("/anmelden", data={"password": PASSWORD})
    assert response.status_code == 303
    cookie = response.headers["set-cookie"].lower()
    assert "httponly" in cookie
    assert "samesite=strict" in cookie

    assert client.get("/").text == "s3cret"
    assert client.get("/assets/app.js").text == "ok"
    assert client.get("/api/accounts", headers={TOKEN_HEADER: "s3cret"}).status_code == 200
    # The cookie alone is not enough for the API (CSRF protection).
    assert client.get("/api/accounts").status_code == 401
    assert client.get("/api/backup/download").status_code == 401


def test_wrong_password_and_lock(app: FastAPI) -> None:
    client = browser(app)
    for _ in range(MAX_FAILED_LOGINS):
        response = client.post("/anmelden", data={"password": "falsch"})
        assert response.status_code == 401
        assert "set-cookie" not in response.headers
    assert client.post("/anmelden", data={"password": PASSWORD}).status_code == 429
    # Other devices are not affected.
    other = browser(app, client=("192.168.178.21", 1))
    assert other.post("/anmelden", data={"password": PASSWORD}).status_code == 303


def test_invented_cookie_is_rejected(app: FastAPI) -> None:
    client = browser(app)
    client.cookies.set(SESSION_COOKIE, "erfunden")
    assert client.get("/").status_code == 303


def test_large_login_request_is_rejected(app: FastAPI) -> None:
    assert browser(app).post("/anmelden", data={"password": "x" * 5000}).status_code == 413


def test_public_address_is_rejected_even_for_the_login(app: FastAPI) -> None:
    client = browser(app, client=("93.184.216.34", 1))
    assert client.get("/anmelden").status_code == 403


@pytest.mark.parametrize(
    ("host", "status"),
    [
        ("192.168.178.50:8080", 200),
        ("raspberrypi.fritz.box:8080", 200),
        ("RaspberryPi.local", 200),
        ("evil.example", 400),
        ("raspberrypi.evil.example", 400),
    ],
)
def test_host_names(app: FastAPI, host: str, status: int) -> None:
    assert browser(app).get("/anmelden", headers={"Host": host}).status_code == status


def test_home_addresses() -> None:
    for address in ("192.168.0.2", "10.1.2.3", "172.31.0.1", "127.0.0.1"):
        assert is_home_address(address)
    for address in ("8.8.8.8", "172.32.0.1", "2001:db8::1", "", "testclient"):
        assert not is_home_address(address)


def test_extra_host_names() -> None:
    names = home_host_names("pi.example.org", ["", " Finanzen.Zuhause "])
    assert {"pi", "pi.local", "finanzen.zuhause", "localhost"} <= names
    assert "" not in names


def test_sessions_and_lock_expire() -> None:
    now = [0.0]
    sessions = SessionStore(clock=lambda: now[0])
    limiter = LoginLimiter(clock=lambda: now[0])
    session_id = sessions.create()
    assert [limiter.try_attempt("a") for _ in range(MAX_FAILED_LOGINS + 1)][-2:] == [True, False]
    now[0] = LOCK_SECONDS
    assert limiter.try_attempt("a")
    assert sessions.is_valid(session_id)
    now[0] = SESSION_SECONDS
    assert not sessions.is_valid(session_id)
