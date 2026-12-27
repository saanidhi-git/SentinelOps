"""Describe evidence in a sentence or two, using an LLM only when its answer can be checked."""

import json
from typing import Literal

import structlog
from core.resilience.provider_chain import AllProvidersFailedError
from core.resilience.resilient_llm_client import ResilientLLMClient
from core.security.sanitizer import UNTRUSTED_NOTICE, wrap_untrusted
from pydantic import BaseModel, Field

from agents._base.report import Evidence, IncidentContext

logger = structlog.get_logger(__name__)

_INSTRUCTIONS = (
    "You help on-call engineers. In at most three sentences, say what the evidence shows "
    "about the incident. State only what the evidence says and do not guess a root cause. "
    "List the ids of all evidence you used. " + UNTRUSTED_NOTICE
)


class CitedSummary(BaseModel):
    summary: str = Field(min_length=1, max_length=1000)
    evidence_ids: list[str] = Field(min_length=1)


class Summarizer:
    def __init__(self, llm: ResilientLLMClient) -> None:
        self._llm = llm

    async def summarize(
        self, incident: IncidentContext, evidence: list[Evidence]
    ) -> tuple[str, Literal["llm", "rules"]]:
        """`evidence` must not be empty. Returns the text and who wrote it."""
        facts = json.dumps([item.model_dump(include={"id", "summary"}) for item in evidence])
        question = "\n".join(
            [
                wrap_untrusted("alert", f"{incident.title}\n{incident.summary}", 2000),
                wrap_untrusted("evidence", facts),
            ]
        )
        try:
            answer = (await self._llm.generate(_INSTRUCTIONS, question, CitedSummary)).value
        except AllProvidersFailedError:
            return _plain_summary(evidence), "rules"
        invented = set(answer.evidence_ids) - {item.id for item in evidence}
        if invented:
            logger.warning("summary_cited_unknown_evidence", ids=sorted(invented)[:5])
            return _plain_summary(evidence), "rules"
        return answer.summary, "llm"


def _plain_summary(evidence: list[Evidence]) -> str:
    strongest = sorted(evidence, key=lambda item: item.strength, reverse=True)[:3]
    return " ".join(item.summary for item in strongest)
