from fastapi.testclient import TestClient
from sqlalchemy import Engine

from localledger.api.app import create_app
from localledger.api.deps import TOKEN_HEADER
from localledger.db.session import create_session_factory


def test_requests_without_token_are_rejected(client: TestClient) -> None:
    for headers in ({TOKEN_HEADER: ""}, {TOKEN_HEADER: "falsch"}):
        response = client.get("/api/categories", headers=headers)
        assert response.status_code == 401
        assert response.json()["detail"] == "Sitzungstoken fehlt oder ist falsch."


def test_request_without_header_is_rejected(engine: Engine) -> None:
    app = create_app(create_session_factory(engine), "t", allowed_hosts=["testserver"])
    with TestClient(app) as anonymous:
        assert anonymous.get("/api/accounts").status_code == 401
        assert anonymous.post("/api/rules/apply").status_code == 401


def test_foreign_host_is_rejected(engine: Engine) -> None:
    app = create_app(create_session_factory(engine), "t")  # default: local hosts only
    with TestClient(app, base_url="http://evil.example", headers={TOKEN_HEADER: "t"}) as c:
        assert c.get("/api/accounts").status_code == 400
    with TestClient(app, base_url="http://127.0.0.1:8123", headers={TOKEN_HEADER: "t"}) as c:
        assert c.get("/api/accounts").status_code == 200


def test_docs_are_disabled_by_default(client: TestClient) -> None:
    assert client.get("/api/docs").status_code == 404
    assert client.get("/api/openapi.json").status_code == 404


def test_no_cors_headers(client: TestClient) -> None:
    response = client.get("/api/accounts", headers={"Origin": "http://evil.example"})
    assert "access-control-allow-origin" not in response.headers
