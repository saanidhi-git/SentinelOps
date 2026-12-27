"""Celery application. Start a worker from apps/api-server/src with:

celery -A workers.celery_app worker --loglevel=info      (on Windows add --pool=solo)
"""

from celery import Celery
from core.config import get_settings

_settings = get_settings()

celery_app = Celery("sentinelops", broker=_settings.redis_url, include=["workers.tasks"])
celery_app.conf.update(
    # Results live in the database.
    task_ignore_result=True,
    task_serializer="json",
    accept_content=["json"],
    # Investigations are long, so a worker takes one at a time instead of hoarding them.
    worker_prefetch_multiplier=1,
    broker_connection_retry_on_startup=True,
    broker_transport_options={"socket_connect_timeout": 5, "socket_timeout": 5},
)
