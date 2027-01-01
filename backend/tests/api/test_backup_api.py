import re
import sqlite3
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from localledger.api.app import create_app
from localledger.api.backup_target import BackupTarget
from localledger.api.deps import TOKEN_HEADER
from localledger.db.init import prepare_database
from localledger.db.migrate import alembic_config
from localledger.db.session import create_db_engine, create_session_factory, sqlite_url

from .conftest import FIXTURE, TOKEN, upload

FIRST_REVISION = "56a46e3da637"


@pytest.fixture
def file_engine(tmp_path: Path) -> Iterator[Engine]:
    """Database in a file, as in the app (with umlauts in the path)."""
    engine = create_db_engine(sqlite_url(tmp_path / "Daten ä" / "localledger.sqlite"))
    (tmp_path / "Daten ä").mkdir()
    prepare_database(engine)
    yield engine
    engine.dispose()


def make_client(engine: Engine, target: BackupTarget | None) -> TestClient:
    app = create_app(
        create_session_factory(engine), TOKEN, allowed_hosts=["testserver"], backup_target=target
    )
    return TestClient(app, headers={TOKEN_HEADER: TOKEN})


def import_fixture(client: TestClient) -> None:
    preview = client.post(
        "/api/imports/preview", files=upload(("Umsatzübersicht_anonym.csv", FIXTURE.read_bytes()))
    ).json()
    assert client.post(f"/api/imports/{preview['preview_id']}/commit", json={}).status_code == 200


def transaction_count(client: TestClient) -> int:
    return int(client.get("/api/transactions", params={"limit": 1}).json()["total"])


def restore(client: TestClient, data: bytes) -> dict[str, object]:
    response = client.post(
        "/api/backup/restore",
        files={"file": ("sicherung.sqlite", data, "application/octet-stream")},
    )
    body: dict[str, object] = response.json()
    body["status"] = response.status_code
    return body


def test_backup_and_restore_round_trip(file_engine: Engine, tmp_path: Path) -> None:
    folder = tmp_path / "Sicherungen"
    with make_client(file_engine, BackupTarget(folder=folder)) as client:
        import_fixture(client)
        backup = client.post("/api/backup")
        assert backup.status_code == 200, backup.text
        path = Path(backup.json()["path"])
        assert path.parent == folder
        assert path.name.startswith("localledger-backup-")
        data = path.read_bytes()

        # Change data after the backup.
        created = client.post("/api/categories", json={"name": "Neu", "kind": "expense"})
        assert created.status_code == 201

        result = restore(client, data)
        assert result["status"] == 200, result
        assert result["transaction_count"] == 7
        assert transaction_count(client) == 7
        names = [c["name"] for c in client.get("/api/categories").json()]
        assert "Neu" not in names
        # The data before the restore was kept.
        safety = Path(str(result["safety_copy"]))
        assert safety.parent == folder
        assert safety.name.startswith("vor-wiederherstellung-")
        with sqlite3.connect(safety) as connection:
            assert connection.execute(
                "SELECT count(*) FROM category WHERE name = 'Neu'"
            ).fetchone() == (1,)


def test_backup_uses_save_dialog(engine: Engine, tmp_path: Path) -> None:
    chosen = tmp_path / "Meine Sicherung.sqlite"
    asked: list[str] = []

    def dialog(name: str) -> Path | None:
        asked.append(name)
        return chosen

    with make_client(engine, BackupTarget(folder=tmp_path / "x", save_dialog=dialog)) as client:
        assert client.post("/api/backup").json() == {"path": str(chosen)}
    assert asked[0].endswith(".sqlite")
    assert chosen.read_bytes().startswith(b"SQLite format 3\x00")


def test_cancelled_dialog_writes_nothing(engine: Engine, tmp_path: Path) -> None:
    target = BackupTarget(folder=tmp_path / "x", save_dialog=lambda _name: None)
    with make_client(engine, target) as client:
        assert client.post("/api/backup").json() == {"path": None}
    assert not (tmp_path / "x").exists()


def test_restore_migrates_older_backup(engine: Engine, tmp_path: Path) -> None:
    old = tmp_path / "alt.sqlite"
    old_engine = create_db_engine(sqlite_url(old))
    config = alembic_config()
    with old_engine.begin() as connection:
        config.attributes["connection"] = connection
        command.upgrade(config, FIRST_REVISION)
    old_engine.dispose()

    with make_client(engine, BackupTarget(folder=tmp_path / "s")) as client:
        result = restore(client, old.read_bytes())
        assert result["status"] == 200, result
        assert result["transaction_count"] == 0
        # Works with the current schema (column added by the second migration).
        assert client.get("/api/accounts").status_code == 200


def newer_backup(engine: Engine) -> bytes:
    raw = engine.raw_connection()
    try:
        connection = raw.driver_connection
        assert isinstance(connection, sqlite3.Connection)
        copy = sqlite3.connect(":memory:")
        connection.backup(copy)
    finally:
        raw.close()
    copy.execute("UPDATE alembic_version SET version_num = 'ffffffffffff'")
    copy.commit()
    return copy.serialize()


def test_restore_rejects_unusable_files(engine: Engine, tmp_path: Path) -> None:
    empty_db = sqlite3.connect(":memory:")
    empty_db.execute("CREATE TABLE x (id INTEGER)")
    cases = {
        b"Datum;Betrag\n": "keine SQLite-Datenbank",
        empty_db.serialize(): "keine LocalLedger-Sicherung",
        b"SQLite format 3\x00" + b"\x00" * 50: "keine lesbare",
        newer_backup(engine): "neueren LocalLedger-Version",
    }
    with make_client(engine, BackupTarget(folder=tmp_path / "s")) as client:
        import_fixture(client)
        for data, message in cases.items():
            result = restore(client, data)
            assert result["status"] == 422, (message, result)
            assert message in str(result["detail"])
        # Nothing was replaced and no safety copy was needed.
        assert transaction_count(client) == 7
    assert not (tmp_path / "s").exists()


def test_download_can_be_restored(file_engine: Engine, tmp_path: Path) -> None:
    folder = tmp_path / "Sicherungen"
    with make_client(file_engine, BackupTarget(folder=folder, download=True)) as client:
        assert client.get("/api/backup").json() == {"download": True}
        import_fixture(client)
        response = client.get("/api/backup/download")
        assert response.status_code == 200
        assert re.fullmatch(
            r'attachment; filename="localledger-backup-[\d-]+\.sqlite"',
            response.headers["content-disposition"],
        )
        assert response.headers["cache-control"] == "no-store"
        # The download leaves no copy on the server.
        assert not folder.exists()
        result = restore(client, response.content)
        assert result["status"] == 200, result
        assert result["transaction_count"] == 7


def test_no_download_by_default(engine: Engine, tmp_path: Path) -> None:
    with make_client(engine, BackupTarget(folder=tmp_path)) as client:
        assert client.get("/api/backup").json() == {"download": False}


def test_backup_without_target_is_unavailable(client: TestClient) -> None:
    assert client.post("/api/backup").status_code == 503
