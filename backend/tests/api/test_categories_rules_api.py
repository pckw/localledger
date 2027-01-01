from fastapi.testclient import TestClient


def categories(client: TestClient) -> dict[str, dict[str, object]]:
    return {c["name"]: c for c in client.get("/api/categories").json()}


def cid(client: TestClient, name: str) -> int:
    return int(categories(client)[name]["id"])  # type: ignore[call-overload]


def test_list_categories_with_usage(client: TestClient, categorized: int) -> None:
    by_name = categories(client)
    assert by_name["Lebensmittel"]["transaction_count"] == 1
    assert by_name["Lebensmittel"]["parent_id"] == by_name["Lebenshaltung"]["id"]
    assert by_name["Umbuchungen"]["kind"] == "transfer"


def test_category_crud(client: TestClient, imported: int) -> None:
    parent = cid(client, "Freizeit")
    created = client.post("/api/categories", json={"name": " Sport ", "parent_id": parent})
    assert created.status_code == 201
    sport = created.json()
    assert (sport["name"], sport["kind"], sport["color"]) == ("Sport", "expense", "#76b7b2")

    assert (
        client.post("/api/categories", json={"name": "sport", "parent_id": parent}).status_code
        == 409
    )
    assert client.post("/api/categories", json={"name": "Neu"}).status_code == 422  # kind missing
    sub_of_sub = client.post("/api/categories", json={"name": "X", "parent_id": sport["id"]})
    assert sub_of_sub.status_code == 422

    main = client.post("/api/categories", json={"name": "Haustier", "kind": "expense"}).json()
    moved = client.patch(f"/api/categories/{sport['id']}", json={"parent_id": main["id"]})
    assert moved.json()["parent_id"] == main["id"]
    promoted = client.patch(f"/api/categories/{sport['id']}", json={"parent_id": None})
    assert promoted.json()["parent_id"] is None
    renamed = client.patch(f"/api/categories/{sport['id']}", json={"name": "Sport & Fitness"})
    assert (renamed.json()["name"], renamed.json()["parent_id"]) == ("Sport & Fitness", None)

    assert client.delete(f"/api/categories/{sport['id']}").status_code == 204
    assert client.patch(f"/api/categories/{sport['id']}", json={}).status_code == 404


def test_archive_category(client: TestClient, imported: int) -> None:
    food = cid(client, "Lebensmittel")
    archived = client.patch(f"/api/categories/{food}", json={"archived": True})
    assert archived.json()["archived"] is True


def test_delete_used_category(client: TestClient, imported: int) -> None:
    food = cid(client, "Lebensmittel")
    rule = {
        "name": "REWE",
        "category_id": food,
        "conditions": [{"field": "counterparty", "operator": "contains", "value": "rewe"}],
    }
    assert client.post("/api/rules", json=rule).status_code == 201
    other_rule = {**rule, "name": "Arena", "category_id": cid(client, "Freizeit")}
    other_rule["conditions"] = [{"field": "counterparty", "operator": "contains", "value": "arena"}]
    client.post("/api/rules", json=other_rule)
    client.post("/api/rules/apply")

    assert client.delete(f"/api/categories/{food}").status_code == 204

    assert "Lebensmittel" not in categories(client)
    rewe = client.get("/api/transactions", params={"q": "REWE"}).json()["items"][0]
    assert (rewe["category_id"], rewe["category_source"]) == (None, "none")
    assert [r["name"] for r in client.get("/api/rules").json()] == ["Arena"]


def test_delete_main_category_with_subcategories(client: TestClient, imported: int) -> None:
    main = cid(client, "Lebenshaltung")
    subs = [c["name"] for c in categories(client).values() if c["parent_id"] == main]
    assert "Lebensmittel" in subs

    assert client.delete(f"/api/categories/{main}").status_code == 204

    remaining = categories(client)
    assert "Lebenshaltung" not in remaining
    assert not set(subs) & set(remaining)
    assert client.delete(f"/api/categories/{main}").status_code == 404


def test_rule_lifecycle(client: TestClient, imported: int) -> None:
    rule = {
        "name": "Netflix-Erstattung",
        "category_id": cid(client, "Erstattungen"),
        "conditions": [
            {"field": "booking_text", "operator": "equals", "value": "Dauerauftragsgutschrift"},
            {"field": "direction", "operator": "is", "value": "income"},
        ],
    }
    tested = client.post("/api/rules/test", json=rule).json()
    assert (tested["matching_count"], tested["would_change_count"]) == (1, 1)

    created = client.post("/api/rules", json=rule)
    assert created.status_code == 201
    rule_id = created.json()["id"]
    assert created.json()["conditions"][0]["field"] == "booking_text"

    assert client.post("/api/rules/apply").json() == {"count": 1}
    assert client.post("/api/rules/apply").json() == {"count": 0}
    netflix = client.get("/api/transactions", params={"q": "mustermann"}).json()["items"][0]
    assert (netflix["category_source"], netflix["rule_id"]) == ("rule", rule_id)

    patched = client.patch(f"/api/rules/{rule_id}", json={"priority": 5, "active": False})
    assert (patched.json()["priority"], patched.json()["active"]) == (5, False)
    assert len(patched.json()["conditions"]) == 2

    second = client.post(
        "/api/rules",
        json={
            "name": "Café",
            "category_id": cid(client, "Ausgehen"),
            "conditions": [{"field": "counterparty", "operator": "contains", "value": "café"}],
        },
    ).json()
    order = client.post("/api/rules/reorder", json={"rule_ids": [second["id"], rule_id]}).json()
    assert [r["id"] for r in order] == [second["id"], rule_id]

    assert client.delete(f"/api/rules/{rule_id}").status_code == 204
    assert [r["id"] for r in client.get("/api/rules").json()] == [second["id"]]


def test_invalid_rules(client: TestClient, imported: int) -> None:
    base = {"name": "x", "category_id": cid(client, "Ausgehen")}
    bad_regex = {**base, "conditions": [{"field": "purpose", "operator": "regex", "value": "("}]}
    response = client.post("/api/rules", json=bad_regex)
    assert response.status_code == 422
    assert "regulärer Ausdruck" in response.json()["detail"]
    assert client.post("/api/rules", json={**base, "conditions": []}).status_code == 422
    bad_field = {**base, "conditions": [{"field": "foo", "operator": "is", "value": "x"}]}
    assert client.post("/api/rules", json=bad_field).status_code == 422
    assert client.patch("/api/rules/999", json={"priority": 1}).status_code == 404


def test_suggest_rule(client: TestClient, categorized: int) -> None:
    rewe = client.get("/api/transactions", params={"q": "rewe"}).json()["items"][0]
    suggestion = client.get("/api/rules/suggest", params={"transaction_id": rewe["id"]}).json()
    assert suggestion["conditions"][0] == {
        "field": "counterparty",
        "operator": "equals",
        "value": "REWE Markt GmbH",
    }
    assert suggestion["created_from_transaction_id"] == rewe["id"]
    assert client.post("/api/rules", json=suggestion).status_code == 201


def test_deleted_category_frees_manual_transactions(client: TestClient, imported: int) -> None:
    """Also a category kept after its rule was deleted becomes uncategorized."""
    food = cid(client, "Lebensmittel")
    rule = client.post(
        "/api/rules",
        json={
            "name": "REWE",
            "category_id": food,
            "conditions": [{"field": "counterparty", "operator": "contains", "value": "rewe"}],
        },
    ).json()
    client.post("/api/rules/apply")
    client.delete(f"/api/rules/{rule['id']}")
    rewe = client.get("/api/transactions", params={"q": "REWE"}).json()["items"][0]
    assert (rewe["category_id"], rewe["category_source"]) == (food, "kept")

    assert client.delete(f"/api/categories/{food}").status_code == 204

    rewe = client.get("/api/transactions", params={"q": "REWE"}).json()["items"][0]
    assert (rewe["category_id"], rewe["category_source"]) == (None, "none")
    # Free for rules again.
    ausgehen = cid(client, "Ausgehen")
    client.post(
        "/api/rules",
        json={
            "name": "REWE neu",
            "category_id": ausgehen,
            "conditions": [{"field": "counterparty", "operator": "contains", "value": "rewe"}],
        },
    )
    client.post("/api/rules/apply")
    rewe = client.get("/api/transactions", params={"q": "REWE"}).json()["items"][0]
    assert (rewe["category_id"], rewe["category_source"]) == (ausgehen, "rule")


def test_create_apply_and_revert_rule(client: TestClient, imported: int) -> None:
    rule = {
        "name": "REWE",
        "category_id": cid(client, "Lebensmittel"),
        "conditions": [{"field": "counterparty", "operator": "contains", "value": "rewe"}],
    }

    def rewe() -> dict[str, object]:
        item: dict[str, object] = client.get("/api/transactions", params={"q": "REWE"}).json()[
            "items"
        ][0]
        return item

    response = client.post("/api/rules/create-and-apply", json=rule)
    assert response.status_code == 201, response.text
    applied = response.json()
    assert applied["previous"] == [
        {"transaction_id": rewe()["id"], "category_id": None, "rule_id": None}
    ]
    assert rewe()["category_source"] == "rule"

    url = f"/api/rules/{applied['rule']['id']}/revert"
    assert client.post(url, json={"previous": applied["previous"]}).json() == {"count": 1}
    assert (rewe()["category_id"], rewe()["category_source"]) == (None, "none")
    assert client.get("/api/rules").json() == []
    assert client.post(url, json={"previous": []}).status_code == 404
