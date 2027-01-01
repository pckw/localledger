"""Entry point for ``uv run localledger`` and ``python -m localledger``.

Normal start: prepare the database, start the API on 127.0.0.1 (random
port, new session token) in a background thread and open the window.
``--dev``: API only, on a fixed port with a fixed token, for the Vite
dev server (ADR 0008).
``--serve``: server for browsers in the home network with a password, no
window (ADR 0013); ``--set-password`` sets that password.
``--check``: check an installation (database, migrations, frontend, window
backend) without opening a window; used by the packaging CI.
"""

import argparse
import getpass
import logging
import os
import secrets
import socket
import sys
from pathlib import Path

from localledger import __version__
from localledger.api.app import create_app
from localledger.api.backup_target import BackupTarget
from localledger.api.lan_access import LanAccess, home_host_names
from localledger.config import (
    dev_port,
    dev_token,
    frontend_dir,
    load_settings,
    read_env,
    server_host_names,
    server_port,
)
from localledger.db.init import init_database
from localledger.db.session import create_session_factory
from localledger.platform import window
from localledger.server import LOCALHOST, BackgroundServer, serve_lan
from localledger.services.password_service import (
    MIN_PASSWORD_LENGTH,
    load_password_hash,
    save_password,
)

DEBUG_ENV_VAR = "LOCALLEDGER_DEBUG"

log = logging.getLogger("localledger")


def _parse_args(argv: list[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(prog="localledger", description="LocalLedger")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--dev",
        action="store_true",
        help="Nur das Backend starten (für den Vite-Dev-Server), ohne Fenster",
    )
    mode.add_argument(
        "--serve",
        action="store_true",
        help="Als Server im Heimnetz starten (Browser-Zugriff mit Passwort), ohne Fenster",
    )
    mode.add_argument(
        "--set-password",
        action="store_true",
        help="Passwort für den Server-Modus festlegen und beenden",
    )
    mode.add_argument(
        "--check",
        action="store_true",
        help="Installation prüfen (Datenbank, Frontend, Fenster-Bibliothek) und beenden",
    )
    return parser.parse_args(argv)


def _ensure_std_streams() -> None:
    """The packaged Windows app has no console: give print() somewhere to write."""
    for name in ("stdout", "stderr"):
        if getattr(sys, name) is None:
            setattr(sys, name, Path(os.devnull).open("w", encoding="utf-8"))  # noqa: SIM115


def run_check() -> int:
    """Start everything except the window; exit code 0 if it all works."""
    static_dir = frontend_dir()
    problems: list[str] = []
    if not (static_dir / "index.html").is_file():
        problems.append(f"Frontend fehlt ({static_dir})")
    try:
        window.check_backend()
    except Exception as exc:  # report every kind of import failure
        problems.append(f"Fenster-Bibliothek {window.backend_module()} fehlt: {exc!r}")
    try:
        settings = load_settings()
        engine = init_database(settings)
        app = create_app(create_session_factory(engine), secrets.token_urlsafe(32))
        server = BackgroundServer(app)
        server.start()
        server.stop()
        engine.dispose()
    except Exception as exc:  # database or server could not start
        problems.append(f"Datenbank oder Server: {exc!r}")
    for problem in problems:
        print(problem, file=sys.stderr)
    if not problems:
        print(f"LocalLedger {__version__}: alles in Ordnung ({settings.database_path})")
    return 1 if problems else 0


def run_dev() -> int:
    """API on a fixed port for ``pnpm dev``; stops with Ctrl+C."""
    settings = load_settings()
    engine = init_database(settings)
    app = create_app(
        create_session_factory(engine),
        dev_token(),
        enable_docs=True,
        # No window, so no dialog: backups go to the backup folder.
        backup_target=BackupTarget(folder=settings.backup_dir),
    )
    server = BackgroundServer(app, port=dev_port())
    server.start()
    print(f"LocalLedger-Backend (Dev) läuft auf {server.url}, Datenbank: {settings.database_path}")
    print(f"API-Dokumentation: {server.url}api/docs (beenden mit Strg+C)")
    try:
        server.join()
    except KeyboardInterrupt:
        pass
    finally:
        server.stop()
        engine.dispose()
    return 0


def _find_frontend() -> Path | None:
    """The built frontend; prints a hint if it is missing."""
    static_dir = frontend_dir()
    if (static_dir / "index.html").is_file():
        return static_dir
    print(
        f"Das Frontend wurde nicht gefunden ({static_dir}). "
        "Bitte im Ordner frontend/ einmal `pnpm build` ausführen.",
        file=sys.stderr,
    )
    return None


def run_set_password() -> int:
    """Ask for the server password (hidden input) and store its hash."""
    password = getpass.getpass("Neues Passwort für LocalLedger: ")
    if len(password) < MIN_PASSWORD_LENGTH:
        print(
            f"Das Passwort braucht mindestens {MIN_PASSWORD_LENGTH} Zeichen.",
            file=sys.stderr,
        )
        return 1
    if getpass.getpass("Passwort wiederholen: ") != password:
        print("Die Eingaben stimmen nicht überein.", file=sys.stderr)
        return 1
    save_password(load_settings().password_path, password)
    print("Passwort gespeichert. Es gilt ab dem nächsten Start des Servers.")
    return 0


def run_serve() -> int:
    """Serve the app to browsers in the home network until the process is stopped."""
    static_dir = _find_frontend()
    if static_dir is None:
        return 1
    settings = load_settings()
    password_hash = load_password_hash(settings.password_path)
    if password_hash is None:
        print(
            "Es ist noch kein Passwort festgelegt. Bitte zuerst "
            "`localledger --set-password` ausführen.",
            file=sys.stderr,
        )
        return 1
    engine = init_database(settings)
    device_name = socket.gethostname()
    app = create_app(
        create_session_factory(engine),
        secrets.token_urlsafe(32),
        frontend_dir=static_dir,
        backup_target=BackupTarget(folder=settings.backup_dir, download=True),
        lan_access=LanAccess(password_hash, home_host_names(device_name, server_host_names())),
    )
    port = server_port()
    print(f"LocalLedger-Server startet auf Port {port} (http://{device_name}:{port}/)")
    try:
        serve_lan(app, port)
    except KeyboardInterrupt:
        pass
    finally:
        engine.dispose()
    return 0


def run_app() -> int:
    """Start the API and open the window; everything stops when it is closed."""
    static_dir = _find_frontend()
    if static_dir is None:
        return 1

    settings = load_settings()
    engine = init_database(settings)
    app = create_app(
        create_session_factory(engine),
        secrets.token_urlsafe(32),
        frontend_dir=static_dir,
        backup_target=BackupTarget(folder=settings.backup_dir, save_dialog=window.ask_save_path),
    )
    server = BackgroundServer(app)
    server.start()
    log.debug("Server listening on %s:%s", LOCALHOST, server.port)
    try:
        window.open_window(server.url, debug=bool(read_env(DEBUG_ENV_VAR)))
    finally:
        server.stop()
        engine.dispose()
    return 0


def main(argv: list[str] | None = None) -> int:
    _ensure_std_streams()
    args = _parse_args(argv)
    if args.check:
        return run_check()
    if args.set_password:
        return run_set_password()
    if args.serve:
        return run_serve()
    return run_dev() if args.dev else run_app()


if __name__ == "__main__":
    sys.exit(main())
