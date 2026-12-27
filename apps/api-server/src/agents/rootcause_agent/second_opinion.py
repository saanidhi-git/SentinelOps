"""Ask an LLM to pick from the ranked causes. It cannot add a cause of its own."""

import json

import structlog
from causality.ranking import Candidate
from causality.signals import Signal
from core.resilience.provider_chain import AllProvidersFailedError
from core.resilience.resilient_llm_client import ResilientLLMClient
from core.security.sanitizer import UNTRUSTED_NOTICE, wrap_untrusted
from pydantic import BaseModel, Field

from agents._base.report import IncidentContext

logger = structlog.get_logger(__name__)

_INSTRUCTIONS = (
    "You are an experienced site reliability engineer. Choose which candidate most likely "
    "started the incident, by its id, and explain why in at most three sentences. Use only "
    'the facts given. Answer "unclear" as the id if the facts do not support a choice. '
    + UNTRUSTED_NOTICE
)
UNCLEAR = "unclear"


class Opinion(BaseModel):
    candidate_id: str
    explanation: str = Field(min_length=1, max_length=1000)


async def ask_second_opinion(
    llm: ResilientLLMClient,
    incident: IncidentContext,
    signals: list[Signal],
    candidates: list[Candidate],
) -> Opinion | None:
    """Return None when no LLM is available or its answer cannot be used."""
    facts = [signal.model_dump(mode="json", exclude={"strength"}) for signal in signals]
    # Alphabetical, so the order does not give away our own ranking.
    ids = sorted(candidate.evidence_id for candidate in candidates)
    question = "\n".join(
        [
            wrap_untrusted("alert", f"{incident.title}\n{incident.summary}", 2000),
            wrap_untrusted("facts", json.dumps(facts)),
            f"Candidate ids: {', '.join(ids)}",
        ]
    )
    try:
        opinion = (await llm.generate(_INSTRUCTIONS, question, Opinion)).value
    except AllProvidersFailedError:
        return None
    if opinion.candidate_id not in [*ids, UNCLEAR]:
        logger.warning("opinion_named_unknown_cause", candidate_id=opinion.candidate_id[:100])
        return None
    return opinion
