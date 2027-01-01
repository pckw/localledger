from collections.abc import Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine

from localledger.api.app import create_app
from localledger.api.deps import TOKEN_HEADER
from localledger.db.session import create_session_factory

TOKEN = "test-token"
FIXTURE = Path(__file__).parent.parent / "fixtures" / "Umsatzübersicht_anonym.csv"


@pytest.fixture
def client(engine: Engine) -> Iterator[TestClient]:
    app = create_app(create_session_factory(engine), TOKEN, allowed_hosts=["testserver"])
    with TestClient(app, headers={TOKEN_HEADER: TOKEN}) as test_client:
        yield test_client


def upload(*files: tuple[str, bytes]) -> list[tuple[str, tuple[str, bytes, str]]]:
    return [("files", (name, data, "text/csv")) for name, data in files]


@pytest.fixture
def imported(client: TestClient) -> int:
    """Import the fixture through the API; returns the account id."""
    preview = client.post(
        "/api/imports/preview", files=upload(("Umsatzübersicht_anonym.csv", FIXTURE.read_bytes()))
    ).json()
    result = client.post(f"/api/imports/{preview['preview_id']}/commit", json={})
    assert result.status_code == 200, result.text
    account_id: int = result.json()["account_id"]
    return account_id


# What the fixture's bank categories used to assign (bank categories are ignored now).
FIXTURE_CATEGORIES = {
    "REWE Markt GmbH": "Lebensmittel",
    "Café Muster": "Ausgehen",
    "Beispiel Arbeitgeber GmbH": "Gehalt",
    "Hausverwaltung Beispiel": "Miete",
    "BESUCH ACTION ARENA": "Ärzte & Krankenhaus",
}


@pytest.fixture
def categorized(client: TestClient, imported: int) -> int:
    """The imported fixture with categories set by hand; returns the account id."""
    ids = {c["name"]: c["id"] for c in client.get("/api/categories").json()}
    for counterparty, category in FIXTURE_CATEGORIES.items():
        items = client.get("/api/transactions", params={"q": counterparty}).json()["items"]
        response = client.post(
            "/api/transactions/bulk-categorize",
            json={"transaction_ids": [t["id"] for t in items], "category_id": ids[category]},
        )
        assert response.status_code == 200, response.text
    return imported
