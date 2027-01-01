from collections.abc import Iterator
from pathlib import Path

import pytest
from sqlalchemy import Engine
from sqlalchemy.orm import Session

from localledger.config import DATA_DIR_ENV_VAR
from localledger.db.init import prepare_database
from localledger.db.session import create_db_engine, create_session_factory


@pytest.fixture(autouse=True)
def isolated_data_dir(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    """Never touch the real user data directory in tests."""
    data_dir = tmp_path / "data"
    monkeypatch.setenv(DATA_DIR_ENV_VAR, str(data_dir))
    return data_dir


@pytest.fixture
def engine() -> Iterator[Engine]:
    """Migrated and seeded in-memory SQLite database."""
    db_engine = create_db_engine("sqlite://")
    prepare_database(db_engine)
    yield db_engine
    db_engine.dispose()


@pytest.fixture
def session(engine: Engine) -> Iterator[Session]:
    factory = create_session_factory(engine)
    with factory() as db_session:
        yield db_session
        db_session.rollback()
