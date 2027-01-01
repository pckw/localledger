from pathlib import Path

from fastapi.testclient import TestClient

FIXTURE = Path(__file__).parent.parent / "fixtures" / "Umsatzübersicht_anonym.csv"


def upload(*files: tuple[str, bytes]) -> list[tuple[str, tuple[str, bytes, str]]]:
    return [("files", (name, data, "text/csv")) for name, data in files]


def foreign_export() -> bytes:
    text = FIXTURE.read_bytes().decode("utf-8-sig").replace("999999999", "555555555")
    return text.encode("utf-8-sig")


def test_preview_and_commit(client: TestClient) -> None:
    response = client.post(
        "/api/imports/preview", files=upload(("Umsatzübersicht_anonym.csv", FIXTURE.read_bytes()))
    )
    assert response.status_code == 200, response.text
    preview = response.json()
    assert preview["can_commit"] is True
    assert preview["account_exists"] is False
    assert (preview["new_count"], preview["pending_skipped"], preview["error_count"]) == (7, 2, 0)
    assert preview["period_start"] == "2026-11-28"
    assert preview["gaps"] == []
    assert preview["files"][0]["file_name"] == "Umsatzübersicht_anonym.csv"
    assert preview["files"][0]["balance_cents"] == 523535

    # Nothing written yet.
    assert client.get("/api/accounts").json() == []

    result = client.post(
        f"/api/imports/{preview['preview_id']}/commit", json={"account_name": "Mein Giro"}
    )
    assert result.status_code == 200, result.text
    body = result.json()
    assert body["new_count"] == 7
    assert body["uncategorized_count"] == 7  # no rules yet, bank categories are ignored

    [account] = client.get("/api/accounts").json()
    assert (account["name"], account["account_number"]) == ("Mein Giro", "999999999")
    assert (account["balance_cents"], account["balance_date"]) == (523535, "2026-12-19")
    assert account["transaction_count"] == 7

    [batch] = client.get("/api/imports").json()
    assert (batch["rows_new"], batch["rows_pending_skipped"]) == (7, 2)

    # A preview can be committed only once.
    again = client.post(f"/api/imports/{preview['preview_id']}/commit", json={})
    assert again.status_code == 404


def test_reimport_shows_hint_and_adds_nothing(client: TestClient, imported: int) -> None:
    preview = client.post(
        "/api/imports/preview", files=upload(("nochmal.csv", FIXTURE.read_bytes()))
    ).json()
    assert preview["files"][0]["already_imported"] is True
    assert (preview["new_count"], preview["duplicate_count"]) == (0, 7)
    result = client.post(f"/api/imports/{preview['preview_id']}/commit", json={}).json()
    assert result["new_count"] == 0


def test_multiple_files_in_one_preview(client: TestClient) -> None:
    preview = client.post(
        "/api/imports/preview",
        files=upload(("a.csv", FIXTURE.read_bytes()), ("b.csv", FIXTURE.read_bytes())),
    ).json()
    assert [f["file_name"] for f in preview["files"]] == ["a.csv", "b.csv"]
    assert preview["files"][1]["duplicate_in_run"] is True
    assert preview["new_count"] == 7


def test_foreign_account_is_rejected(client: TestClient, imported: int) -> None:
    preview = client.post("/api/imports/preview", files=upload(("x.csv", foreign_export()))).json()
    assert preview["can_commit"] is False
    assert "555555555" in preview["problems"][0]

    response = client.post(f"/api/imports/{preview['preview_id']}/commit", json={})
    assert response.status_code == 422
    assert response.json()["detail"] == "Der Import wurde abgelehnt."
    assert "555555555" in response.json()["problems"][0]


def test_unknown_format_in_preview(client: TestClient) -> None:
    preview = client.post("/api/imports/preview", files=upload(("x.csv", b"Datum;Betrag\n"))).json()
    assert preview["can_commit"] is False
    assert "nicht erkannt" in preview["files"][0]["fatal_error"]


def test_preview_requires_files(client: TestClient) -> None:
    assert client.post("/api/imports/preview").status_code == 422


def test_discarded_preview_cannot_be_committed(client: TestClient) -> None:
    preview = client.post(
        "/api/imports/preview", files=upload(("Umsatzübersicht_anonym.csv", FIXTURE.read_bytes()))
    ).json()

    assert client.delete(f"/api/imports/{preview['preview_id']}").status_code == 204
    # Discarding twice (or an unknown id) is harmless.
    assert client.delete(f"/api/imports/{preview['preview_id']}").status_code == 204

    assert client.post(f"/api/imports/{preview['preview_id']}/commit", json={}).status_code == 404
    assert client.get("/api/accounts").json() == []
