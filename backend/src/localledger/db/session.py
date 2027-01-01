"""Engine and session factory for the local SQLite database."""

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, StaticPool, create_engine, event
from sqlalchemy.engine import URL
from sqlalchemy.orm import Session, sessionmaker

from localledger.domain.normalize import normalize_text


def sqlite_url(path: Path) -> URL:
    """Build a SQLite URL for a file path (works with Windows paths and umlauts)."""
    return URL.create("sqlite", database=str(path))


def _configure_connection(dbapi_connection: Any, _connection_record: Any) -> None:
    # SQLite does not enforce foreign keys unless enabled per connection.
    cursor = dbapi_connection.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()
    # Unicode-aware normalization for searches (SQLite's lower() is ASCII only).
    dbapi_connection.create_function("fp_normalize", 1, normalize_text, deterministic=True)


def create_db_engine(url: URL | str) -> Engine:
    """Create an engine with foreign key enforcement.

    ``sqlite://`` (in-memory) uses a single shared connection so that
    migrations and sessions see the same database (tests).
    """
    url = URL.create("sqlite") if url == "sqlite://" else url
    is_memory = isinstance(url, URL) and url.drivername == "sqlite" and not url.database
    if is_memory:
        engine = create_engine(url, poolclass=StaticPool, connect_args={"check_same_thread": False})
    else:
        # The API serves requests from a thread pool.
        engine = create_engine(url, connect_args={"check_same_thread": False})
    event.listen(engine, "connect", _configure_connection)
    return engine


def create_session_factory(engine: Engine) -> sessionmaker[Session]:
    return sessionmaker(bind=engine, expire_on_commit=False)
