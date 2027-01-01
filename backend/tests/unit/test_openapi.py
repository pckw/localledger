from pathlib import Path

from localledger.api.openapi import build_openapi, render_openapi

GENERATED = Path(__file__).parents[3] / "frontend" / "src" / "api" / "openapi.json"


def test_openapi_contains_routes_and_token_scheme() -> None:
    schema = build_openapi()
    assert "/api/imports/preview" in schema["paths"]
    assert "/api/reports/by-category" in schema["paths"]
    assert schema["components"]["securitySchemes"]["APIKeyHeader"]["name"] == (
        "X-LocalLedger-Token"
    )


def test_frontend_api_description_is_up_to_date() -> None:
    """Run `pnpm gen:api` in frontend/ when this fails."""
    assert GENERATED.read_text(encoding="utf-8") == render_openapi()
