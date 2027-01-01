"""Application settings: where data lives."""

import os
from dataclasses import dataclass
from pathlib import Path

from localledger.platform.paths import LEGACY_APP_NAME, user_data_dir

DATA_DIR_ENV_VAR = "LOCALLEDGER_DATA_DIR"
DATABASE_FILE_NAME = "localledger.sqlite"
# Up to version 1.0.0 the app was called Finanzplaner (ADR 0015).
LEGACY_DATABASE_FILE_NAME = "finanzplaner.sqlite"
ENV_PREFIX = "LOCALLEDGER_"
LEGACY_ENV_PREFIX = "FINANZPLANER_"
BACKUP_DIR_NAME = "Sicherungen"
PASSWORD_FILE_NAME = "server-passwort"


@dataclass(frozen=True)
class Settings:
    data_dir: Path

    @property
    def database_path(self) -> Path:
        """An existing database keeps the file name from before the renaming."""
        current = self.data_dir / DATABASE_FILE_NAME
        legacy = self.data_dir / LEGACY_DATABASE_FILE_NAME
        return legacy if legacy.is_file() and not current.is_file() else current

    @property
    def backup_dir(self) -> Path:
        """Safety copies before a restore, and backups without a window."""
        return self.data_dir / BACKUP_DIR_NAME

    @property
    def password_path(self) -> Path:
        """Password hash of the server mode; not part of backups."""
        return self.data_dir / PASSWORD_FILE_NAME


def read_env(name: str) -> str | None:
    """Value of a ``LOCALLEDGER_…`` variable, or of its old ``FINANZPLANER_…`` name."""
    legacy_name = LEGACY_ENV_PREFIX + name.removeprefix(ENV_PREFIX)
    return os.environ.get(name) or os.environ.get(legacy_name)


def _default_data_dir() -> Path:
    """The platform default; data from before the renaming stays where it is."""
    current = Settings(user_data_dir())
    legacy = Settings(user_data_dir(LEGACY_APP_NAME))
    if legacy.database_path.is_file() and not current.database_path.is_file():
        return legacy.data_dir
    return current.data_dir


def load_settings() -> Settings:
    """Build settings from the environment.

    ``LOCALLEDGER_DATA_DIR`` overrides the platform default, e.g. for
    development or tests.
    """
    override = read_env(DATA_DIR_ENV_VAR)
    data_dir = Path(override).expanduser() if override else _default_data_dir()
    return Settings(data_dir=data_dir)


# --- Desktop shell (AP7) ---------------------------------------------------

FRONTEND_DIR_ENV_VAR = "LOCALLEDGER_FRONTEND_DIR"
DEV_TOKEN_ENV_VAR = "LOCALLEDGER_DEV_TOKEN"
DEV_PORT_ENV_VAR = "LOCALLEDGER_DEV_PORT"
DEFAULT_DEV_TOKEN = "localledger-dev"
DEFAULT_DEV_PORT = 8765

# Built frontend inside the package (used by the packaged app, AP12) ...
_PACKAGED_FRONTEND = Path(__file__).resolve().parent / "web"
# ... or in the source checkout: backend/src/localledger -> frontend/dist
_CHECKOUT_FRONTEND = Path(__file__).resolve().parents[3] / "frontend" / "dist"


def frontend_dir() -> Path:
    """Directory with the built frontend (``index.html`` and ``assets/``)."""
    override = read_env(FRONTEND_DIR_ENV_VAR)
    if override:
        return Path(override).expanduser()
    if (_PACKAGED_FRONTEND / "index.html").is_file():
        return _PACKAGED_FRONTEND
    return _CHECKOUT_FRONTEND


def dev_token() -> str:
    return read_env(DEV_TOKEN_ENV_VAR) or DEFAULT_DEV_TOKEN


def dev_port() -> int:
    value = read_env(DEV_PORT_ENV_VAR)
    return int(value) if value else DEFAULT_DEV_PORT


# --- Server mode in the home network (ADR 0013) -----------------------------

SERVER_PORT_ENV_VAR = "LOCALLEDGER_PORT"
SERVER_HOSTS_ENV_VAR = "LOCALLEDGER_HOSTNAMES"
DEFAULT_SERVER_PORT = 8080


def server_port() -> int:
    value = read_env(SERVER_PORT_ENV_VAR)
    return int(value) if value else DEFAULT_SERVER_PORT


def server_host_names() -> list[str]:
    """Additional host names (comma separated) for reaching the server."""
    return (read_env(SERVER_HOSTS_ENV_VAR) or "").split(",")
