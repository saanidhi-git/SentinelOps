from api.middleware.error_handler import register_error_handlers
from core.exceptions import NotFoundError
from fastapi import FastAPI
from fastapi.testclient import TestClient


def make_client() -> TestClient:
    app = FastAPI()
    register_error_handlers(app)

    @app.get("/missing")
    async def missing():
        raise NotFoundError("Incident not found")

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
