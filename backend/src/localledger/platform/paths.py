"""OS-specific location of the user data directory."""

import sys
from pathlib import Path

import platformdirs

APP_NAME = "LocalLedger"
# Name of the app up to version 1.0.0 (ADR 0015).
LEGACY_APP_NAME = "Finanzplaner"


def user_data_dir(app_name: str = APP_NAME) -> Path:
    """Return the per-user data directory (not created here).

    macOS: ~/Library/Application Support/LocalLedger
    Windows: %LOCALAPPDATA%\\LocalLedger
    Linux: ~/.local/share/localledger (lower case, XDG convention)
    """
    folder = app_name.lower() if sys.platform.startswith("linux") else app_name
    return Path(platformdirs.user_data_dir(folder, appauthor=False, roaming=False))
