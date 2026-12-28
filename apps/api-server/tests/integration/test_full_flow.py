"""The whole path: API, PostgreSQL, and a separate Celery worker reached through Redis."""

import os
import subprocess
import sys
import time
from pathlib import Path

import pytest
from api_helpers import headers_for, running_api
from core.config import get_settings
from core.security.permissions import Role

SOURCE = Path(__file__).resolve().parents[2] / "src"
ALERT = {"title": "OOM", "source": "test", "service": "payment-api", "severity": "high"}
# Nothing listens on port 1, so no monitoring system is contacted.
OFFLINE = {
    "prometheus_url": "http://127.0.0.1:1",
    "loki_url": "http://127.0.0.1:1",
    "github_owner": "",
    "llm_base_url": "",
    "llm_secondary_base_url": "",
    "llm_local_base_url": "",
    "qdrant_url": "",
    "embedding_base_url": "",
    "tool_timeout_seconds": 0.5,
}


def investigate(client, seconds: float) -> dict:
    client.headers.update(headers_for(client, Role.OPERATOR))
    incident_id = client.post("/incidents/webhook", json=ALERT).json()["id"]
    started = client.post(f"/incidents/{incident_id}/investigations")
    assert started.status_code == 202, started.text
    deadline = time.monotonic() + seconds
    while time.monotonic() < deadline:
        body = client.get(f"/investigations/{started.json()['id']}").json()
        if body["finished_at"]:
            return body
        time.sleep(0.2)
    raise AssertionError("investigation did not finish")


def test_investigation_inside_the_api(postgres_url):
    with running_api(postgres_url, **OFFLINE) as client:
        body = investigate(client, seconds=30)
    assert body["status"] == "completed"
    assert "synthesis" in body["steps"]


@pytest.fixture
def worker(postgres_url, redis_url, monkeypatch, tmp_path):
    """A real worker process with the same settings as the API."""
    settings = OFFLINE | {
        "app_env": "test",
        "database_url": postgres_url,
        "redis_url": redis_url,
    }
    for name, value in settings.items():
        monkeypatch.setenv(name.upper(), str(value))
    # The API side of Celery reads its Redis address from the same settings.
    get_settings.cache_clear()
    log = tmp_path / "worker.log"
    command = [sys.executable, "-m", "celery", "-A", "workers.celery_app", "worker", "--pool=solo"]
    with log.open("wb") as output:
        process = subprocess.Popen(
            command, cwd=SOURCE, env=os.environ.copy(), stdout=output, stderr=subprocess.STDOUT
        )
        try:
            yield process
        finally:
            process.terminate()
            process.wait(timeout=20)
            print(log.read_text(errors="replace"))


def test_investigation_in_a_celery_worker(worker, postgres_url, redis_url):
    options = OFFLINE | {"investigation_runner": "celery", "redis_url": redis_url}
    with running_api(postgres_url, **options) as client:
        body = investigate(client, seconds=60)
    assert worker.poll() is None
    assert body["status"] == "completed"
