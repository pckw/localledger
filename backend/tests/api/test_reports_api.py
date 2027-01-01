from fastapi.testclient import TestClient


def test_report_by_category(client: TestClient, categorized: int) -> None:
    response = client.get(
        "/api/reports/by-category", params={"from": "2026-12-01", "to": "2026-12-31"}
    )
    assert response.status_code == 200, response.text
    report = response.json()
    assert report["income_cents"] == 345678 + 899
    assert report["expense_cents"] == -125000 - 3617 - 700
    assert report["balance_cents"] == 345678 + 899 - 125000 - 3617 - 700
    assert report["previous_period"] == {"start": "2026-11-01", "end": "2026-11-30"}
    # "Gesundheit" only has a value in the previous period (November).
    assert [r["name"] for r in report["expenses"]] == [
        "Wohnen",
        "Lebenshaltung",
        "Freizeit",
        "Gesundheit",
    ]
    assert report["expenses"][1]["children"][0]["name"] == "Lebensmittel"
    assert report["expense_totals"]["previous"] == -2500


def test_report_monthly(client: TestClient, categorized: int) -> None:
    rows = client.get(
        "/api/reports/monthly", params={"from": "2026-11-01", "to": "2026-12-31"}
    ).json()
    assert [(r["year"], r["month"]) for r in rows] == [(2026, 11), (2026, 12)]
    assert rows[0]["expense_cents"] == -2500
    assert sum(item["total_cents"] for item in rows[1]["expenses_by_main_category"]) == -129317
    assert sum(item["total_cents"] for item in rows[1]["expenses_by_category"]) == -129317


def test_invalid_period(client: TestClient) -> None:
    response = client.get(
        "/api/reports/by-category", params={"from": "2026-12-31", "to": "2026-12-01"}
    )
    assert response.status_code == 422
    assert client.get("/api/reports/by-category").status_code == 422


def test_running_costs(client: TestClient, categorized: int) -> None:
    # The fixture only covers November and December, so no month is complete.
    report = client.get("/api/reports/running-costs").json()
    assert (report["period"], report["months"], report["available_months"]) == (None, 0, 0)
    assert report["has_categories"] is False

    housing = next(c for c in client.get("/api/categories").json() if c["name"] == "Wohnen")
    assert housing["running_cost"] is False
    changed = client.patch(f"/api/categories/{housing['id']}", json={"running_cost": True})
    assert changed.json()["running_cost"] is True
    marked = [c["name"] for c in client.get("/api/categories").json() if c["running_cost"]]
    assert set(marked) == {"Wohnen", "Miete", "Nebenkosten", "Renovierung & Instandhaltung"}
    assert client.get("/api/reports/running-costs").json()["has_categories"] is True

    assert client.get("/api/reports/running-costs", params={"months": 0}).status_code == 422


def test_manual_running_cost_value(client: TestClient, categorized: int) -> None:
    rent = next(c for c in client.get("/api/categories").json() if c["name"] == "Miete")
    url = f"/api/categories/{rent['id']}"
    assert rent["running_cost_manual_cents"] is None

    changed = client.patch(url, json={"running_cost_manual_cents": -98765}).json()
    assert changed["running_cost_manual_cents"] == -98765
    # Only sent fields change.
    assert client.patch(url, json={"running_cost": True}).json()["running_cost_manual_cents"] == (
        -98765
    )
    reset = client.patch(url, json={"running_cost_manual_cents": None}).json()
    assert reset["running_cost_manual_cents"] is None
    for invalid in (10**13, 1.5, "abc"):
        response = client.patch(url, json={"running_cost_manual_cents": invalid})
        assert response.status_code == 422


def test_manual_month_and_year_are_set_together(client: TestClient, categorized: int) -> None:
    rent = next(c for c in client.get("/api/categories").json() if c["name"] == "Miete")

    def patch(**changes: int | None) -> tuple[int | None, int | None]:
        body = client.patch(f"/api/categories/{rent['id']}", json=changes).json()
        return body["running_cost_manual_cents"], body["running_cost_manual_year_cents"]

    assert patch(running_cost_manual_cents=-5000) == (-5000, -60000)
    assert patch(running_cost_manual_year_cents=-100000) == (-8333, -100000)
    assert patch(running_cost_manual_year_cents=None) == (None, None)
    assert patch(running_cost_manual_year_cents=0) == (0, 0)
    assert patch(running_cost_manual_cents=None) == (None, None)

    both = {"running_cost_manual_cents": -1, "running_cost_manual_year_cents": -1}
    assert client.patch(f"/api/categories/{rent['id']}", json=both).status_code == 422
