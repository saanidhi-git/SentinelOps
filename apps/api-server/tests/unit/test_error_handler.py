from api.middleware.error_handler import register_error_handlers
from core.exceptions import NotFoundError, RateLimitError
from fastapi import FastAPI
from fastapi.testclient import TestClient


def make_client() -> TestClient:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/missing")
    async def missing():
        raise NotFoundError("Incident not found")

    @app.get("/number/{value}")
    async def number(value: int):
        return value

    @app.get("/busy")
    async def busy():
        raise RateLimitError(retry_after=7)

    @app.get("/crash")
    async def crash():
        raise RuntimeError("secret detail")

    return TestClient(app, raise_server_exceptions=False)


def test_known_error_keeps_its_status_and_code():
    response = make_client().get("/missing")
    assert response.status_code == 404
    assert response.json() == {"error": {"code": "not_found", "message": "Incident not found"}}


def test_unexpected_error_does_not_leak_details():
    response = make_client().get("/crash")
    assert response.status_code == 500
    assert "secret detail" not in response.text


def test_error_headers_reach_the_client():
    response = make_client().get("/busy")
    assert response.status_code == 429
    assert response.headers["Retry-After"] == "7"


def test_invalid_request_names_the_field_but_not_the_value():
    response = make_client().get("/number/my-secret")
    assert response.status_code == 422
    assert response.json()["error"]["fields"][0]["field"] == "path.value"
    assert "my-secret" not in response.text
