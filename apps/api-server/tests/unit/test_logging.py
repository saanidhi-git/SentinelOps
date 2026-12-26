import json

import pytest
import structlog
from core.config import Settings
from core.logging import configure_logging


@pytest.fixture(autouse=True)
def restore_logging():
    yield
    structlog.reset_defaults()


def test_logs_outside_development_are_json_and_respect_level(capsys):
    configure_logging(Settings(_env_file=None, app_env="test", log_level="INFO"))
    logger = structlog.get_logger()
    logger.debug("hidden")
    logger.info("incident_created", service="payment-api")

    lines = capsys.readouterr().out.strip().splitlines()
    assert len(lines) == 1
    event = json.loads(lines[0])
    assert event["event"] == "incident_created"
    assert event["service"] == "payment-api"
    assert event["level"] == "info"
