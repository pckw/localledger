"""Backup and restore of the whole database (ADR 0009).

A backup is a plain SQLite file. Export uses SQLite's serialization, so it
is consistent even while the app is running. Restore validates the file,
keeps a safety copy of the current data, copies the backup into the live
database with SQLite's backup API and migrates it to the current schema.
"""

import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path

from alembic.script import ScriptDirectory
from sqlalchemy import Engine, func, select
from sqlalchemy.orm import Session

from localledger.db.migrate import alembic_config, upgrade_to_head
from localledger.db.models import Transaction
from localledger.db.repositories.splits import counted
from localledger.services.errors import InvalidRequestError

BACKUP_SUFFIX = ".sqlite"
SQLITE_HEADER = b"SQLite format 3\x00"
REQUIRED_TABLES = frozenset(
    {"alembic_version", "account", "import_batch", "category", "rule", "transaction"}
)


class BackupError(InvalidRequestError):
    """The uploaded file is not a usable LocalLedger backup."""


@dataclass(frozen=True)
class RestoreResult:
    safety_copy: Path
    transaction_count: int


def backup_file_name(now: datetime, prefix: str = "localledger-backup") -> str:
    return f"{prefix}-{now:%Y-%m-%d-%H%M%S}{BACKUP_SUFFIX}"


def export_database(engine: Engine) -> bytes:
    """A consistent snapshot of the database as SQLite file contents."""
    raw = engine.raw_connection()
    try:
        connection = raw.driver_connection
        assert isinstance(connection, sqlite3.Connection)
        return connection.serialize()
    finally:
        raw.close()


def write_backup(engine: Engine, target: Path) -> Path:
    """Write a backup file; a partly written file never replaces an existing one."""
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.with_name(f"{target.name}.tmp")
    temporary.write_bytes(export_database(engine))
    temporary.replace(target)
    return target


def _known_revisions() -> set[str]:
    script = ScriptDirectory.from_config(alembic_config())
    return {revision.revision for revision in script.walk_revisions()}


def open_backup(data: bytes) -> sqlite3.Connection:
    """Load and check a backup in memory. Raises ``BackupError`` if unusable."""
    if not data.startswith(SQLITE_HEADER):
        raise BackupError("Die Datei ist keine SQLite-Datenbank.")
    connection = sqlite3.connect(":memory:")
    try:
        connection.deserialize(data)
        if connection.execute("PRAGMA integrity_check").fetchone() != ("ok",):
            raise BackupError("Die Sicherung ist beschädigt.")
        tables = {
            row[0]
            for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")
        }
        if not REQUIRED_TABLES.issubset(tables):
            raise BackupError("Die Datei ist keine LocalLedger-Sicherung.")
        versions = {row[0] for row in connection.execute("SELECT version_num FROM alembic_version")}
        if not versions or not versions <= _known_revisions():
            raise BackupError(
                "Die Sicherung stammt von einer neueren LocalLedger-Version und kann "
                "nicht wiederhergestellt werden."
            )
    except sqlite3.DatabaseError as exc:
        connection.close()
        raise BackupError("Die Datei ist keine lesbare SQLite-Datenbank.") from exc
    except BackupError:
        connection.close()
        raise
    return connection


def restore_database(engine: Engine, data: bytes, safety_dir: Path, now: datetime) -> RestoreResult:
    """Replace all data with the backup; the previous data is kept as a file first."""
    source = open_backup(data)
    try:
        safety_copy = write_backup(
            engine, safety_dir / backup_file_name(now, prefix="vor-wiederherstellung")
        )
        raw = engine.raw_connection()
        try:
            target = raw.driver_connection
            assert isinstance(target, sqlite3.Connection)
            source.backup(target)
        finally:
            raw.close()
    finally:
        source.close()
    # Other connections of the pool see the new contents (same SQLite file);
    # backups from older versions get the current schema.
    upgrade_to_head(engine)
    with Session(engine) as session:
        count = session.scalar(select(func.count(Transaction.id)).where(counted())) or 0
    return RestoreResult(safety_copy=safety_copy, transaction_count=count)
