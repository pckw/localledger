import sys
from pathlib import Path

import pytest

from localledger import config
from localledger.config import DATA_DIR_ENV_VAR, SERVER_PORT_ENV_VAR, load_settings, server_port
from localledger.platform.paths import APP_NAME, LEGACY_APP_NAME, user_data_dir


def test_env_var_overrides_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    target = tmp_path / "Umsätze & Daten"
    monkeypatch.setenv(DATA_DIR_ENV_VAR, str(target))

    settings = load_settings()

    assert settings.data_dir == target
    assert settings.database_path == target / "localledger.sqlite"


@pytest.fixture
def default_dirs(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    """Default data directories (current, legacy) below ``tmp_path``, without override."""
    monkeypatch.delenv(DATA_DIR_ENV_VAR, raising=False)
    monkeypatch.setattr(config, "user_data_dir", lambda name=APP_NAME: tmp_path / name)
    return tmp_path / APP_NAME, tmp_path / LEGACY_APP_NAME


def test_new_installation_uses_new_names(default_dirs: tuple[Path, Path]) -> None:
    current, _ = default_dirs

    assert load_settings().database_path == current / "localledger.sqlite"


def test_data_from_before_the_renaming_is_still_used(default_dirs: tuple[Path, Path]) -> None:
    _, legacy = default_dirs
    legacy.mkdir()
    (legacy / "finanzplaner.sqlite").touch()

    settings = load_settings()

    assert settings.database_path == legacy / "finanzplaner.sqlite"
    assert settings.backup_dir == legacy / "Sicherungen"
    assert settings.password_path == legacy / "server-passwort"


def test_new_database_wins_over_legacy_data(default_dirs: tuple[Path, Path]) -> None:
    current, legacy = default_dirs
    for path in (current / "localledger.sqlite", legacy / "finanzplaner.sqlite"):
        path.parent.mkdir()
        path.touch()

    assert load_settings().database_path == current / "localledger.sqlite"


def test_legacy_database_in_overridden_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv(DATA_DIR_ENV_VAR, str(tmp_path))
    (tmp_path / "finanzplaner.sqlite").touch()

    assert load_settings().database_path == tmp_path / "finanzplaner.sqlite"


def test_legacy_environment_variables_still_work(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv(SERVER_PORT_ENV_VAR, raising=False)
    monkeypatch.setenv("FINANZPLANER_PORT", "9000")
    assert server_port() == 9000

    monkeypatch.setenv(SERVER_PORT_ENV_VAR, "9001")
    assert server_port() == 9001


def test_user_data_dir_follows_platform_convention() -> None:
    path = user_data_dir()
    expected_name = "localledger" if sys.platform.startswith("linux") else "LocalLedger"

    assert path.is_absolute()
    assert path.name == expected_name
