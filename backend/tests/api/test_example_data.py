from pathlib import Path

from fastapi.testclient import TestClient

from .conftest import upload

EXAMPLE = Path(__file__).parent.parent / "fixtures" / "Umsatzübersicht_beispiel_12_monate.csv"


def test_example_file_is_up_to_date() -> None:
    from tests.fixtures.beispieldaten import build

    assert EXAMPLE.read_text(encoding="utf-8-sig") == build()


def test_example_file_imports_twelve_months(client: TestClient) -> None:
    preview = client.post(
        "/api/imports/preview", files=upload((EXAMPLE.name, EXAMPLE.read_bytes()))
    ).json()
    assert preview["error_count"] == 0
    assert preview["pending_skipped"] == 2
    assert preview["gaps"] == []
    result = client.post(f"/api/imports/{preview['preview_id']}/commit", json={})
    assert result.status_code == 200, result.text

    page = client.get("/api/transactions", params={"limit": 1}).json()
    assert 450 <= page["total"] <= 600
    months = client.get("/api/reports/monthly", params={"from": "2025-12-01", "to": "2026-12-31"})
    assert months.status_code == 200, months.text
    assert len(months.json()) == 13
