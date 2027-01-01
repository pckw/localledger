"""Access control for the server mode in the home network (ADR 0013).

Every request must come from a private network address, use a known host
name (protects against DNS rebinding) and carry a login cookie. The session
token of ADR 0008 is still needed for the API; as it is part of the page, it
is only handed out after the login.
"""

import secrets
import threading
import time
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from ipaddress import IPv4Address, IPv6Address, ip_address, ip_network
from typing import Annotated

from fastapi import FastAPI, Form, Request, Response, status
from fastapi.responses import HTMLResponse, JSONResponse, PlainTextResponse, RedirectResponse
from starlette.middleware.base import RequestResponseEndpoint

from localledger.services.password_service import verify_password

LOGIN_PATH = "/anmelden"
SESSION_COOKIE = "localledger_sitzung"
SESSION_SECONDS = 7 * 24 * 60 * 60
MAX_LOGIN_BYTES = 4096
MAX_FAILED_LOGINS = 5
LOCK_SECONDS = 60

_HOME_NETWORKS = tuple(
    ip_network(network)
    for network in ("127.0.0.0/8", "10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")
)
# Suffixes that home routers and mDNS append to a device name.
_HOME_SUFFIXES = ("", ".local", ".fritz.box", ".lan", ".home", ".home.arpa", ".internal")

Clock = Callable[[], float]


def _parse_ip(value: str) -> IPv4Address | IPv6Address | None:
    try:
        return ip_address(value)
    except ValueError:
        return None


def is_home_address(value: str) -> bool:
    address = _parse_ip(value)
    return address is not None and any(address in network for network in _HOME_NETWORKS)


def home_host_names(device_name: str, extra: Sequence[str] = ()) -> frozenset[str]:
    """Names under which browsers may reach this device."""
    device = device_name.lower().split(".")[0]
    names = {"localhost", *(name.strip().lower() for name in extra if name.strip())}
    if device:
        names.update(device + suffix for suffix in _HOME_SUFFIXES)
    return frozenset(names)


class SessionStore:
    """Logged-in browsers; kept in memory, so a restart logs everyone out."""

    def __init__(self, clock: Clock = time.monotonic) -> None:
        self._expiry: dict[str, float] = {}
        self._clock = clock
        self._lock = threading.Lock()

    def create(self) -> str:
        session_id = secrets.token_urlsafe(32)
        now = self._clock()
        with self._lock:
            self._expiry = {key: end for key, end in self._expiry.items() if end > now}
            self._expiry[session_id] = now + SESSION_SECONDS
        return session_id

    def is_valid(self, session_id: str | None) -> bool:
        if session_id is None:
            return False
        with self._lock:
            return self._expiry.get(session_id, float("-inf")) > self._clock()


class LoginLimiter:
    """Limits password attempts per client address."""

    def __init__(self, clock: Clock = time.monotonic) -> None:
        self._attempts: dict[str, tuple[int, float]] = {}
        self._clock = clock
        self._lock = threading.Lock()

    def try_attempt(self, client: str) -> bool:
        """Count an attempt before it is checked, so parallel guesses count too."""
        now = self._clock()
        with self._lock:
            count, last = self._attempts.get(client, (0, now))
            if now - last >= LOCK_SECONDS:
                count = 0
            if count >= MAX_FAILED_LOGINS:
                return False
            self._attempts[client] = (count + 1, now)
            return True

    def reset(self, client: str) -> None:
        with self._lock:
            self._attempts.pop(client, None)


@dataclass(frozen=True)
class LanAccess:
    password_hash: str
    host_names: frozenset[str]
    sessions: SessionStore = field(default_factory=SessionStore)
    limiter: LoginLimiter = field(default_factory=LoginLimiter)

    def is_known_host(self, header: str) -> bool:
        # The server listens on IPv4 only, so the part after ":" is the port.
        host = header.split(":")[0].lower().rstrip(".")
        # Rebinding needs a DNS name, so any address is fine.
        return host in self.host_names or _parse_ip(host) is not None


_LOGIN_PAGE = """<!doctype html>
<html lang="de">
<head>
<meta charset="utf-8" />
<meta name="viewport" content="width=device-width, initial-scale=1" />
<title>LocalLedger: Anmelden</title>
<style>
:root { color-scheme: light dark; font-family: system-ui, sans-serif; }
body { display: grid; place-items: center; min-height: 90vh; margin: 0; }
form { display: grid; gap: 0.75rem; width: min(20rem, 90vw); }
input, button { font: inherit; padding: 0.6rem; }
</style>
</head>
<body>
<form method="post" action="anmelden">
<h1>LocalLedger</h1>
<!--message-->
<label for="password">Passwort</label>
<input id="password" name="password" type="password"
  autocomplete="current-password" required autofocus />
<button type="submit">Anmelden</button>
</form>
</body>
</html>
"""


def _login_page(message: str = "", status_code: int = status.HTTP_200_OK) -> HTMLResponse:
    html = f'<p role="alert">{message}</p>' if message else ""
    return HTMLResponse(
        _LOGIN_PAGE.replace("<!--message-->", html),
        status_code=status_code,
        headers={"Cache-Control": "no-store"},
    )


def _client(request: Request) -> str:
    return request.client.host if request.client else ""


def _oversized_login(request: Request) -> bool:
    length = request.headers.get("content-length", "")
    return not length.isdecimal() or int(length) > MAX_LOGIN_BYTES


def register_lan_access(app: FastAPI, access: LanAccess) -> None:
    """Add the login page and protect everything else, including the frontend."""

    @app.middleware("http")
    async def guard(request: Request, call_next: RequestResponseEndpoint) -> Response:
        if not is_home_address(_client(request)):
            return PlainTextResponse("Nur aus dem Heimnetz erreichbar.", status_code=403)
        if not access.is_known_host(request.headers.get("host", "")):
            return PlainTextResponse("Unbekannter Hostname.", status_code=400)
        path = request.url.path
        if path == LOGIN_PATH:
            if request.method == "POST" and _oversized_login(request):
                return PlainTextResponse("Ungültige Anfrage.", status_code=413)
            return await call_next(request)
        if access.sessions.is_valid(request.cookies.get(SESSION_COOKIE)):
            return await call_next(request)
        if path.startswith("/api") or request.method not in ("GET", "HEAD"):
            return JSONResponse(
                {"detail": "Bitte die Seite neu laden und anmelden.", "problems": []},
                status_code=status.HTTP_401_UNAUTHORIZED,
            )
        return RedirectResponse(LOGIN_PATH, status_code=status.HTTP_303_SEE_OTHER)

    @app.get(LOGIN_PATH, include_in_schema=False)
    def login_form() -> HTMLResponse:
        return _login_page()

    # Not async: the deliberately slow hash runs in the thread pool.
    @app.post(LOGIN_PATH, include_in_schema=False)
    def login(request: Request, password: Annotated[str, Form()] = "") -> Response:
        client = _client(request)
        if not access.limiter.try_attempt(client):
            return _login_page(
                "Zu viele Versuche. Bitte eine Minute warten.",
                status.HTTP_429_TOO_MANY_REQUESTS,
            )
        if not verify_password(password, access.password_hash):
            return _login_page("Das Passwort ist falsch.", status.HTTP_401_UNAUTHORIZED)
        access.limiter.reset(client)
        response = RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
        # No "secure" flag: the home network uses plain HTTP (ADR 0013).
        response.set_cookie(
            SESSION_COOKIE,
            access.sessions.create(),
            max_age=SESSION_SECONDS,
            httponly=True,
            samesite="strict",
        )
        return response
