from pathlib import Path
from typing import Any

from fastapi.testclient import TestClient

from .conftest import FIXTURE, upload

FINANZBLICK = Path(__file__).parents[1] / "fixtures" / "finanzblick_anonym.csv"
ACCOUNT = "DE89370400440999999999"
OTHER = "DE11520513735120710131"


def preview(
    client: TestClient, data: bytes | None = None, account: str | None = None
) -> dict[str, Any]:
    response = client.post(
        "/api/imports/finanzblick/preview",
        files={"file": ("Buchungsliste.csv", data or FINANZBLICK.read_bytes())},
        data={"account": account} if account else {},
    )
    assert response.status_code == 200, response.text
    return dict(response.json())


def mappings(body: dict[str, Any], **overrides: dict[str, Any]) -> list[dict[str, Any]]:
    """Existing suggestion if there is one, else a new category like in Finanzblick."""
    result = []
    for source in body["categories"]:
        entry: dict[str, Any] = {"parent": source["parent"], "name": source["name"]}
        if source["suggested_category_id"] is not None:
            entry |= {"action": "existing", "category_id": source["suggested_category_id"]}
        else:
            entry |= {
                "action": "new",
                "new_name": source["name"],
                "new_parent": source["parent"],
                "new_kind": source["suggested_kind"],
            }
        result.append(overrides.get(source["name"], entry))
    return result


def commit(client: TestClient, body: dict[str, Any], **extra: Any) -> Any:
    payload = {"account": body["selected_account"], "mappings": mappings(body), **extra}
    return client.post(f"/api/imports/finanzblick/{body['preview_id']}/commit", json=payload)


def categories(client: TestClient) -> dict[int, dict[str, Any]]:
    return {c["id"]: c for c in client.get("/api/categories").json()}


def transactions(client: TestClient) -> list[dict[str, Any]]:
    return list(client.get("/api/transactions", params={"limit": 100}).json()["items"])


def bank_preview(client: TestClient, name: str, data: bytes) -> dict[str, Any]:
    return dict(client.post("/api/imports/preview", files=upload((name, data))).json())


def test_several_accounts_need_a_choice(client: TestClient) -> None:
    body = preview(client)
    assert [(a["account"], a["row_count"]) for a in body["accounts"]] == [(ACCOUNT, 6), (OTHER, 1)]
    assert body["selected_account"] is None
    assert body["can_commit"] is False


def test_import_with_existing_and_new_categories(client: TestClient) -> None:
    body = preview(client, account=ACCOUNT)
    assert (body["new_count"], body["duplicate_count"], body["errors"]) == (6, 0, [])
    by_name = {c["name"]: c for c in body["categories"]}
    assert sorted(by_name) == ["Ausbildung", "Gastro", "Miete", "Nahrungsmittel & Getraenke"]
    assert (by_name["Miete"]["count"], by_name["Miete"]["total_cents"]) == (1, 78600)
    assert by_name["Miete"]["suggested_category_id"] is not None

    response = commit(client, body)
    assert response.status_code == 200, response.text
    assert response.json() == {
        "new_count": 6,
        "updated_count": 0,
        "created_categories": 4,  # Gastro (under Freizeit), Haushalt > Nahrung, Ausbildung
        "uncategorized_count": 1,
    }
    known = categories(client)
    rows = {(t["counterparty"], t["amount_cents"]): t for t in transactions(client)}
    bar = rows[("Gaststaette Beispiel", -5600)]
    assert bar["category_source"] == "manual"
    assert bar["note"] == "Geburtstag"
    gastro = known[bar["category_id"]]
    assert (gastro["name"], known[gastro["parent_id"]]["name"]) == ("Gastro", "Freizeit")
    training = known[rows[("Institut Beispiel", -133000)]["category_id"]]
    assert (training["name"], training["parent_id"], training["kind"]) == (
        "Ausbildung",
        None,
        "expense",
    )
    [account] = client.get("/api/accounts").json()
    assert account["account_number"] == "999999999"

    # The same file again adds nothing.
    again = preview(client, account=ACCOUNT)
    assert (again["new_count"], again["duplicate_count"]) == (0, 6)


def test_missing_mapping_is_rejected(client: TestClient) -> None:
    body = preview(client, account=ACCOUNT)
    response = client.post(
        f"/api/imports/finanzblick/{body['preview_id']}/commit",
        json={"account": ACCOUNT, "mappings": []},
    )
    assert response.status_code == 422
    assert client.get("/api/accounts").json() == []
    assert transactions(client) == []


def test_bank_transactions_are_not_imported_twice(client: TestClient, imported: int) -> None:
    rewe = next(t for t in transactions(client) if t["counterparty"].startswith("REWE"))
    day = "{2}.{1}.{0}".format(*rewe["booking_date"].split("-"))
    header = FINANZBLICK.read_text(encoding="utf-8").splitlines()[0]
    line = (
        f"{day};{day};REWE;Einkauf;Lastschrift;-36,17;;;Nahrungsmittel;{ACCOUNT};;;;;"
        "Haushalt;;false;"
    )
    data = f"{header}\n{line}\n".encode()

    body = preview(client, data)
    assert (body["new_count"], body["other_source_count"]) == (0, 1)
    assert body["needs_account_confirmation"] is False  # IBAN ends with the account number
    response = commit(client, body)
    assert response.status_code == 200, response.text
    assert (response.json()["new_count"], response.json()["updated_count"]) == (0, 1)
    updated = next(t for t in transactions(client) if t["id"] == rewe["id"])
    assert updated["category_source"] == "manual"
    assert categories(client)[updated["category_id"]]["name"] == "Nahrungsmittel"


def test_bank_export_after_finanzblick(client: TestClient) -> None:
    header = FINANZBLICK.read_text(encoding="utf-8").splitlines()[0]
    line = "17.12.2026;17.12.2026;REWE;Einkauf;Lastschrift;-36,17;;;;"
    data = f"{header}\n{line}{ACCOUNT};;;;;;;false;\n".encode()
    assert commit(client, preview(client, data)).status_code == 200

    bank = bank_preview(client, "bank.csv", FIXTURE.read_bytes())
    assert bank["problems"] == []
    assert (bank["new_count"], bank["files"][0]["other_source_count"]) == (6, 1)


def test_other_account_needs_confirmation(client: TestClient, imported: int) -> None:
    body = preview(client, account=OTHER)
    assert body["needs_account_confirmation"] is True
    assert commit(client, body).status_code == 422
    assert commit(client, body, confirm_account=True).status_code == 200


def test_bank_import_points_to_finanzblick(client: TestClient) -> None:
    body = bank_preview(client, "Buchungsliste.csv", FINANZBLICK.read_bytes())
    assert "Finanzblick" in body["files"][0]["fatal_error"]
