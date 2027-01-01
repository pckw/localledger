"""Alembic environment.

The database comes from (in this order): a connection passed in by
``localledger.db.migrate`` (app start, tests), ``sqlalchemy.url`` in
alembic.ini, or the app database from ``localledger.config``.
"""

from logging.config import fileConfig

from alembic import context
from sqlalchemy import Connection

from localledger.config import load_settings
from localledger.db.migrate import migration_connection
from localledger.db.models import Base
from localledger.db.session import create_db_engine, sqlite_url

config = context.config

# Only configure logging when run from the CLI, not when called from the app.
if config.config_file_name is not None and "connection" not in config.attributes:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def _url() -> str:
    configured = config.get_main_option("sqlalchemy.url")
    if configured:
        return configured
    settings = load_settings()
    settings.data_dir.mkdir(parents=True, exist_ok=True)
    return sqlite_url(settings.database_path).render_as_string(hide_password=False)


def _run(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        render_as_batch=True,  # SQLite cannot ALTER most things in place
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_offline() -> None:
    context.configure(
        url=_url(),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    connection = config.attributes.get("connection")
    if connection is not None:
        _run(connection)
        return
    engine = create_db_engine(_url())
    with migration_connection(engine) as new_connection:
        _run(new_connection)
    engine.dispose()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
