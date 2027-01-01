"""Run Alembic migrations programmatically (on app start and in tests)."""

from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from alembic import command
from alembic.config import Config
from sqlalchemy import Connection, Engine

# Migrations inside the package (packaged app, see packaging/build.py) ...
_PACKAGED_MIGRATIONS = Path(__file__).resolve().parents[1] / "_alembic"
# ... or in the source checkout: backend/src/localledger/db/migrate.py -> backend/
_BACKEND_DIR = Path(__file__).resolve().parents[3]
ALEMBIC_INI = _BACKEND_DIR / "alembic.ini"
MIGRATIONS_DIR = (
    _PACKAGED_MIGRATIONS
    if (_PACKAGED_MIGRATIONS / "env.py").is_file()
    else _BACKEND_DIR / "alembic"
)


def alembic_config() -> Config:
    config = Config(str(ALEMBIC_INI)) if ALEMBIC_INI.is_file() else Config()
    config.set_main_option("script_location", str(MIGRATIONS_DIR))
    return config


@contextmanager
def migration_connection(engine: Engine) -> Iterator[Connection]:
    """A connection for migrations, with foreign key enforcement off.

    SQLite changes most columns by recreating the table ("batch" mode). With
    foreign keys on, dropping a table that other tables reference fails. As
    SQLite recommends, they are switched off during the migration and checked
    afterwards. ``PRAGMA foreign_keys`` has no effect inside a transaction, so
    it is set before the migration transaction starts.
    """
    with engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()
        try:
            with connection.begin():
                yield connection
                violations = connection.exec_driver_sql("PRAGMA foreign_key_check").fetchall()
                if violations:
                    raise RuntimeError(f"Migration verletzt Fremdschlüssel: {violations[:5]}")
        finally:
            connection.exec_driver_sql("PRAGMA foreign_keys=ON")
            connection.commit()


def upgrade_to_head(engine: Engine) -> None:
    """Apply all pending migrations to the database behind ``engine``."""
    config = alembic_config()
    with migration_connection(engine) as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, "head")
