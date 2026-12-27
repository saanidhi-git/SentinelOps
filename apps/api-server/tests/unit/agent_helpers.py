"""Fakes for agent tests."""

import uuid
from datetime import UTC, datetime

from agents._base.report import IncidentContext
from core.resilience.provider_chain import Provider, ProviderChain
from core.resilience.resilient_llm_client import ResilientLLMClient
from db.models import Severity
from llm_helpers import FakeProvider
from tools.registry import ToolResult

NOON = datetime(2026, 1, 1, 12, tzinfo=UTC)


def make_incident(**changes) -> IncidentContext:
    fields = {
        "id": uuid.UUID(int=1),
        "title": "High error rate",
        "summary": "",
        "service": "payment-api",
        "severity": Severity.MEDIUM,
        "created_at": NOON,
    }
    return IncidentContext(**(fields | changes))


def llm_with(*providers: FakeProvider) -> ResilientLLMClient:
    return ResilientLLMClient(ProviderChain([Provider(p.client) for p in providers]))


NO_LLM = llm_with()


class FakeTools:
    """Answers each tool from a dict. A string is an error, a function gets the arguments."""

    def __init__(self, **answers) -> None:
        self.answers = answers
        self.calls: list[tuple[str, dict]] = []

    async def execute(self, name: str, arguments: dict) -> ToolResult:
        self.calls.append((name, arguments))
        answer = self.answers.get(name, "Unknown tool")
        if callable(answer):
            answer = answer(arguments)
        if isinstance(answer, str):
            return ToolResult(tool=name, ok=False, error=answer)
        return ToolResult(tool=name, ok=True, data=answer)
