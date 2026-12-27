"""Send an approved action to the system that carries it out.

SentinelOps itself has no access to servers. The receiver decides how to restart or roll
back, and checks the signature to know that the request is genuine.
"""

import hashlib
import hmac
import json
import time
import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Protocol

import httpx
from agents.remediation_agent.playbook import Action
from core.config import Settings
from db.models import ApprovalStatus

# The request never left, so nothing can have happened.
_NOT_SENT = (httpx.ConnectError, httpx.ConnectTimeout, httpx.PoolTimeout)


class Executor(Protocol):
    async def send(self, request_id: uuid.UUID, action: Action) -> tuple[ApprovalStatus, str]: ...


def sign(secret: str, timestamp: str, body: bytes) -> str:
    return hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()


class ActionWebhook:
    def __init__(self, http: httpx.AsyncClient, url: str, secret: str) -> None:
        self._http = http
        self._url = url
        self._secret = secret

    async def send(self, request_id: uuid.UUID, action: Action) -> tuple[ApprovalStatus, str]:
        """Sent once and never retried, because repeating a rollback could do harm."""
        body = json.dumps(
            {"id": str(request_id), "action": action.kind, "parameters": action.parameters}
        ).encode()
        timestamp = str(int(time.time()))
        headers = {
            "Content-Type": "application/json",
            "Idempotency-Key": str(request_id),
            "X-SentinelOps-Timestamp": timestamp,
            "X-SentinelOps-Signature": sign(self._secret, timestamp, body),
        }
        try:
            response = await self._http.post(self._url, content=body, headers=headers)
        except _NOT_SENT as exc:
            return ApprovalStatus.FAILED, f"Receiver could not be reached ({type(exc).__name__})"
        except httpx.HTTPError as exc:
            return ApprovalStatus.UNKNOWN, f"No answer from the receiver ({type(exc).__name__})"
        answer = f"Receiver answered with status {response.status_code}"
        if response.is_success:
            return ApprovalStatus.ACCEPTED, answer
        if response.is_server_error:
            return ApprovalStatus.UNKNOWN, answer
        return ApprovalStatus.FAILED, answer


@asynccontextmanager
async def open_executor(settings: Settings) -> AsyncIterator[Executor | None]:
    """None means that people carry out approved actions themselves."""
    if not settings.action_webhook_url:
        yield None
        return
    async with httpx.AsyncClient(timeout=settings.tool_timeout_seconds) as http:
        yield ActionWebhook(
            http, settings.action_webhook_url, settings.action_webhook_secret.get_secret_value()
        )
