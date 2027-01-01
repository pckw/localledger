from fastapi.testclient import TestClient

from .conftest import FIXTURE, upload


def category_id(client: TestClient, name: str) -> int:
    return next(c["id"] for c in client.get("/api/categories").json() if c["name"] == name)


def tx_id(client: TestClient, counterparty: str) -> int:
    items = client.get("/api/transactions", params={"q": counterparty}).json()["items"]
    return int(items[0]["id"])


def test_list_newest_first_with_paging(client: TestClient, imported: int) -> None:
    page = client.get("/api/transactions", params={"limit": 3}).json()
    assert page["total"] == 7
    assert [t["booking_date"] for t in page["items"]] == ["2026-12-17", "2026-12-16", "2026-12-16"]
    rest = client.get("/api/transactions", params={"limit": 3, "offset": 6}).json()
    assert [t["counterparty"] for t in rest["items"]] == ["BESUCH ACTION ARENA"]
    assert client.get("/api/transactions", params={"limit": 0}).status_code == 422


def test_filters(client: TestClient, categorized: int) -> None:
    def count(**params: object) -> int:
        return int(client.get("/api/transactions", params=params).json()["total"])

    assert count(**{"from": "2026-12-01", "to": "2026-12-16"}) == 5
    assert count(direction="income") == 2
    assert count(direction="expense") == 5
    assert count(q="CAFÉ") == 2  # unicode-aware, case-insensitive
    assert count(q="musterstadt") == 3  # purpose
    assert count(q="100%") == 0  # wildcards are escaped
    assert count(uncategorized=True) == 1
    # Drill-down: main category includes subcategories.
    living = category_id(client, "Lebenshaltung")
    assert count(category_id=living) == 1
    assert count(category_id=living, include_subcategories=False) == 0
    assert count(category_id=[living, category_id(client, "Ausgehen")]) == 3
    assert count(category_id=living, uncategorized=True) == 2


def test_by_counterparty(client: TestClient, categorized: int) -> None:
    groups = client.get("/api/transactions/by-counterparty").json()
    assert groups[0]["counterparty"] == "Café Muster"
    assert (groups[0]["count"], groups[0]["total_cents"]) == (2, -700)
    only_open = client.get("/api/transactions/by-counterparty", params={"uncategorized": True})
    assert [g["counterparty"] for g in only_open.json()] == ["Max Mustermann"]


def test_filter_by_counterparty_group(client: TestClient, imported: int) -> None:
    def counterparties(value: str) -> list[str]:
        items = client.get("/api/transactions", params={"counterparty": value}).json()["items"]
        return [t["counterparty"] for t in items]

    # Matches the normalized group key exactly, not as substring.
    assert counterparties("  café   MUSTER ") == ["Café Muster", "Café Muster"]
    assert counterparties("Café") == []


def test_manual_category_note_and_reset(client: TestClient, imported: int) -> None:
    rewe = tx_id(client, "REWE")
    drugstore = category_id(client, "Drogerie")

    response = client.patch(f"/api/transactions/{rewe}", json={"category_id": drugstore})
    assert response.status_code == 200
    assert (response.json()["category_id"], response.json()["category_source"]) == (
        drugstore,
        "manual",
    )

    # Applying rules never overwrites it.
    client.post("/api/rules/apply")
    response = client.patch(f"/api/transactions/{rewe}", json={"note": "  Wocheneinkauf "})
    assert response.json()["note"] == "Wocheneinkauf"
    assert response.json()["category_id"] == drugstore  # untouched when not sent

    # Removing the manual mark keeps the category (automatic, until a rule matches).
    response = client.patch(f"/api/transactions/{rewe}", json={"reset_category": True})
    assert (response.json()["category_id"], response.json()["category_source"]) == (
        drugstore,
        "kept",
    )

    response = client.patch(f"/api/transactions/{rewe}", json={"category_id": None})
    assert (response.json()["category_id"], response.json()["category_source"]) == (None, "manual")


def test_bulk_categorize(client: TestClient, imported: int) -> None:
    ids = [t["id"] for t in client.get("/api/transactions", params={"q": "café"}).json()["items"]]
    response = client.post(
        "/api/transactions/bulk-categorize",
        json={"transaction_ids": ids, "category_id": category_id(client, "Urlaub")},
    )
    assert response.json() == {"count": 2}
    assert (
        client.post(
            "/api/transactions/bulk-categorize", json={"transaction_ids": [], "category_id": None}
        ).status_code
        == 422
    )
    missing = client.post(
        "/api/transactions/bulk-categorize", json={"transaction_ids": [9999], "category_id": None}
    )
    assert missing.status_code == 404


def test_unknown_transaction(client: TestClient, imported: int) -> None:
    response = client.patch("/api/transactions/9999", json={"note": "x"})
    assert response.status_code == 404
    assert response.json()["detail"] == "Umsatz 9999 existiert nicht."


def test_delete_transactions(client: TestClient, categorized: int) -> None:
    def items(**params: object) -> list[dict[str, object]]:
        result: list[dict[str, object]] = client.get(
            "/api/transactions", params={"limit": 100, **params}
        ).json()["items"]
        return result

    coffees = items(q="Café Muster")
    assert len(coffees) == 2  # identical transactions on the same day
    rewe = items(q="REWE")[0]
    total = len(items())
    rule = {
        "name": "REWE",
        "category_id": rewe["category_id"],
        "conditions": [{"field": "counterparty", "operator": "contains", "value": "rewe"}],
        "created_from_transaction_id": rewe["id"],
    }
    assert client.post("/api/rules", json=rule).status_code == 201

    response = client.post(
        "/api/transactions/delete", json={"transaction_ids": [rewe["id"], coffees[0]["id"]]}
    )
    assert response.json() == {"count": 2}
    assert len(items()) == total - 2
    assert len(items(q="Café Muster")) == 1
    # The rule made from the transaction stays.
    assert [r["name"] for r in client.get("/api/rules").json()] == ["REWE"]

    # A later, overlapping export does not bring them back.
    later_export = FIXTURE.read_bytes().replace(b"16:52:44", b"18:00:00")
    preview = client.post(
        "/api/imports/preview", files=upload(("Umsatzübersicht_neu.csv", later_export))
    ).json()
    assert (preview["new_count"], preview["duplicate_count"]) == (0, total)
    assert (
        client.post("/api/transactions/delete", json={"transaction_ids": [rewe["id"]]}).status_code
        == 404
    )
    assert client.post("/api/transactions/delete", json={"transaction_ids": []}).status_code == 422
