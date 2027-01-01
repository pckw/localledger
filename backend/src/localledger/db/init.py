"""Create and migrate the database on app start."""

from sqlalchemy import Engine

from localledger.config import Settings
from localledger.db.migrate import upgrade_to_head
from localledger.db.seed import seed_default_categories
from localledger.db.session import create_db_engine, create_session_factory, sqlite_url


def prepare_database(engine: Engine) -> None:
    """Migrate to the latest schema and create initial data."""
    upgrade_to_head(engine)
    session_factory = create_session_factory(engine)
    with session_factory.begin() as session:
        seed_default_categories(session)


def init_database(settings: Settings) -> Engine:
    """Create the data directory and database file if needed, then migrate."""
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    engine = create_db_engine(sqlite_url(settings.database_path))
    prepare_database(engine)
    return engine
