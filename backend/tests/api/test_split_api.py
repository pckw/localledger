from typing import Any

import pytest
from fastapi.testclient import TestClient

from .conftest import FIXTURE, upload
from .test_transactions_api import category_id, tx_id

MONTH = {"from": "2026-12-01", "to": "2026-12-31"}


def items(client: TestClient, **params: object) -> list[dict[str, Any]]:
    result: list[dict[str, Any]] = client.get("/api/transactions", params=params).json()["items"]
    return result


@pytest.fixture
def split(client: TestClient, categorized: int) -> dict[str, Any]:
    """The REWE transaction (-36,17 €) split into groceries and drugstore."""
    response = client.put(
        f"/api/transactions/{tx_id(client, 'REWE')}/split",
        json={
            "parts": [
                {"amount_cents": -2617, "category_id": category_id(client, "Lebensmittel")},
                {
                    "amount_cents": -1000,
                    "category_id": category_id(client, "Drogerie"),
                    "note": " Shampoo ",
                },
            ]
        },
    )
    assert response.status_code == 200, response.text
    result: dict[str, Any] = response.json()
    return result


def test_parts_replace_the_original_in_the_list(client: TestClient, split: dict[str, Any]) -> None:
    original = split["original"]
    assert original["split_total_cents"] is None

    rewe = items(client, q="REWE")
    assert [t["id"] for t in rewe] == [p["id"] for p in split["parts"]]
    assert [t["amount_cents"] for t in rewe] == [-2617, -1000]
    assert [t["note"] for t in rewe] == [None, "Shampoo"]
    for part in rewe:
        assert part["split_parent_id"] == original["id"]
        assert part["split_total_cents"] == -3617
        assert part["category_source"] == "manual"
        for key in ("booking_date", "counterparty", "purpose", "booking_text"):
            assert part[key] == original[key]
    # Parts stay at the position of the original (newest transaction).
    assert [t["id"] for t in items(client, limit=2)] == [t["id"] for t in rewe]
    assert [t["id"] for t in items(client, category_id=category_id(client, "Drogerie"))] == [
        rewe[1]["id"]
    ]
    group = client.get("/api/transactions/by-counterparty", params={"q": "REWE"}).json()[0]
    assert (group["count"], group["total_cents"]) == (2, -3617)
    assert client.get("/api/accounts").json()[0]["transaction_count"] == 8


def test_reports_count_the_parts_once(client: TestClient, categorized: int) -> None:
    def report() -> dict[str, Any]:
        result: dict[str, Any] = client.get("/api/reports/by-category", params=MONTH).json()
        return result

    def monthly() -> list[dict[str, Any]]:
        result: list[dict[str, Any]] = client.get("/api/reports/monthly", params=MONTH).json()
        return result

    before, months_before = report(), monthly()
    drugstore = category_id(client, "Drogerie")
    client.put(
        f"/api/transactions/{tx_id(client, 'REWE')}/split",
        json={"parts": [{"amount_cents": -3000}, {"amount_cents": -617, "category_id": drugstore}]},
    )
    assert report()["expense_cents"] == before["expense_cents"]
    assert report()["balance_cents"] == before["balance_cents"]
    assert monthly()[0]["expense_cents"] == months_before[0]["expense_cents"]
    counts = {c["id"]: c["transaction_count"] for c in client.get("/api/categories").json()}
    assert counts[drugstore] == 1
    assert counts[category_id(client, "Lebensmittel")] == 0


@pytest.mark.parametrize(
    ("amounts", "message"),
    [
        ([-3617], "mindestens zwei Teile"),
        ([-3617, 0], "braucht einen Betrag"),
        ([-3000, -600], "nicht den Betrag"),
    ],
)
def test_invalid_splits(
    client: TestClient, imported: int, amounts: list[int], message: str
) -> None:
    rewe = tx_id(client, "REWE")
    response = client.put(
        f"/api/transactions/{rewe}/split",
        json={"parts": [{"amount_cents": cents} for cents in amounts]},
    )
    assert response.status_code == 422
    assert message in response.json()["detail"]
    assert [t["id"] for t in items(client, q="REWE")] == [rewe]


def test_parts_may_have_different_signs(client: TestClient, imported: int) -> None:
    """E.g. a purchase with a deposit refund on the same receipt."""
    response = client.put(
        f"/api/transactions/{tx_id(client, 'REWE')}/split",
        json={"parts": [{"amount_cents": -4000}, {"amount_cents": 383}]},
    )
    assert response.status_code == 200
    assert [t["amount_cents"] for t in items(client, q="REWE", direction="income")] == [383]


def test_unknown_ids(client: TestClient, imported: int) -> None:
    halves = [{"amount_cents": -3000}, {"amount_cents": -617}]
    assert client.get("/api/transactions/9999/split").status_code == 404
    rewe = tx_id(client, "REWE")
    wrong_category = [{**halves[0], "category_id": 9999}, halves[1]]
    url = f"/api/transactions/{rewe}/split"
    assert client.put(url, json={"parts": wrong_category}).status_code == 404
    foreign_part = [{**halves[0], "id": rewe}, halves[1]]
    assert client.put(url, json={"parts": foreign_part}).status_code == 422
    assert client.delete(url).status_code == 422  # not split


def test_change_a_split(client: TestClient, split: dict[str, Any]) -> None:
    first, second = split["parts"]
    client.patch(f"/api/transactions/{first['id']}", json={"reset_category": True})
    response = client.put(
        f"/api/transactions/{second['id']}/split",  # opened from a part
        json={
            "parts": [
                {
                    "id": first["id"],
                    "amount_cents": -2000,
                    "category_id": first["category_id"],
                },
                {"amount_cents": -1617, "category_id": None, "note": "Neu"},
            ]
        },
    )
    assert response.status_code == 200, response.text
    assert response.json()["original"]["id"] == split["original"]["id"]
    parts = items(client, q="REWE")
    assert [p["amount_cents"] for p in parts] == [-2000, -1617]
    assert parts[0]["id"] == first["id"]
    assert parts[0]["category_source"] == "kept"  # category unchanged: not marked by hand
    assert (parts[1]["category_id"], parts[1]["category_source"]) == (None, "none")


def test_undo_restores_the_original(client: TestClient, split: dict[str, Any]) -> None:
    part = split["parts"][0]["id"]
    assert client.delete(f"/api/transactions/{part}/split").status_code == 204
    assert items(client, q="REWE") == [split["original"]]
    assert client.get(f"/api/transactions/{split['original']['id']}/split").json()["parts"] == []


def test_rules_apply_to_parts_only(client: TestClient, split: dict[str, Any]) -> None:
    part = split["parts"][1]["id"]
    client.patch(f"/api/transactions/{part}", json={"category_id": None})
    client.patch(f"/api/transactions/{part}", json={"reset_category": True})
    rule = {
        "name": "REWE",
        "category_id": category_id(client, "Urlaub"),
        "conditions": [{"field": "counterparty", "operator": "contains", "value": "rewe"}],
    }
    assert client.post("/api/rules/test", json=rule).json()["matching_count"] == 2
    assert client.post("/api/rules", json=rule).status_code == 201
    assert client.post("/api/rules/apply").json() == {"count": 1}
    response = client.post(
        "/api/transactions/bulk-categorize",
        json={"transaction_ids": [split["original"]["id"]], "category_id": None},
    )
    assert response.status_code == 404  # the original has no category of its own anymore


def test_import_recognizes_split_transactions(client: TestClient, split: dict[str, Any]) -> None:
    later_export = FIXTURE.read_bytes().replace(b"16:52:44", b"18:00:00")
    preview = client.post(
        "/api/imports/preview", files=upload(("Umsatzübersicht_neu.csv", later_export))
    ).json()
    assert (preview["new_count"], preview["duplicate_count"]) == (0, 7)


def test_delete_only_as_a_whole(client: TestClient, split: dict[str, Any]) -> None:
    ids = [part["id"] for part in split["parts"]]
    response = client.post("/api/transactions/delete", json={"transaction_ids": ids[:1]})
    assert response.status_code == 422
    assert "nicht einzeln löschen" in response.json()["detail"]
    assert len(items(client, q="REWE")) == 2

    response = client.post("/api/transactions/delete", json={"transaction_ids": ids})
    assert response.json() == {"count": 2}
    assert items(client, q="REWE") == []
    later_export = FIXTURE.read_bytes().replace(b"16:52:44", b"18:00:00")
    preview = client.post(
        "/api/imports/preview", files=upload(("Umsatzübersicht_neu.csv", later_export))
    ).json()
    assert preview["new_count"] == 0


def test_delete_category_of_parts_and_original(client: TestClient, split: dict[str, Any]) -> None:
    groceries = category_id(client, "Lebensmittel")
    assert client.delete(f"/api/categories/{groceries}").status_code in (200, 204)
    assert [p["category_id"] is None for p in items(client, q="REWE")] == [True, False]
    client.delete(f"/api/transactions/{split['original']['id']}/split")
    restored = items(client, q="REWE")[0]
    assert (restored["category_id"], restored["category_source"]) == (None, "none")
