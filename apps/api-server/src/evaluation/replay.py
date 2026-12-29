"""Ask today's rules about old incidents, and compare the answers with the reviews.

Use it after changing the rules: did they get better on incidents that really happened?
Nothing is saved and nothing is carried out.
"""

import uuid

from agents._base.report import IncidentContext
from agents.rootcause_agent.agent import RootCauseAgent
from agents.synthesis_agent import Synthesis
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from db.repositories.review_repo import ReviewRepository
from feedback.reviews import Assessment, assess
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from evaluation.evaluator import named_cause


class Replay(BaseModel):
    incident_id: uuid.UUID
    title: str
    real_cause: str
    answer_then: str | None
    answer_now: str | None

    @property
    def then(self) -> Assessment:
        return assess(self.answer_then, self.real_cause)

    @property
    def now(self) -> Assessment:
        return assess(self.answer_now, self.real_cause)


async def replay_reviewed(
    session: AsyncSession, agent: RootCauseAgent, limit: int = 1000
) -> list[Replay]:
    """Newest first. The stored evidence is used, because old metrics and logs are gone."""
    incidents = IncidentRepository(session)
    investigations = InvestigationRepository(session)
    reviews = ReviewRepository(session)
    replays = []
    for incident_id in await reviews.newest_ids(limit):
        last = await investigations.last_completed(incident_id)
        steps = await investigations.steps(last.id) if last else {}
        if "synthesis" not in steps:
            continue
        incident = await incidents.get(incident_id)
        review = await reviews.get(incident_id)
        root_cause = await agent.analyze(
            IncidentContext.from_incident(incident), Synthesis.model_validate(steps["synthesis"])
        )
        replays.append(
            Replay(
                incident_id=incident_id,
                title=incident.title,
                real_cause=review.cause,
                answer_then=review.suspected_cause,
                answer_now=named_cause(root_cause),
            )
        )
    return replays
