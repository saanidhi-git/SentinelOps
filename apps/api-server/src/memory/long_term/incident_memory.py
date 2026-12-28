"""Remember reviewed incidents and find the ones that look like the current one."""

import asyncio
import uuid
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from datetime import datetime

import httpx
import structlog
from agents._base.report import IncidentContext
from agents.synthesis_agent import Synthesis
from causality.signals import to_signal
from core.config import Settings
from db.models import Incident, Review
from db.repositories.incident_repo import IncidentRepository
from db.repositories.investigation_repo import InvestigationRepository
from db.repositories.review_repo import ReviewRepository
from feedback.reviews import ActionRecord, action_records
from pydantic import BaseModel, Field
from qdrant_client import AsyncQdrantClient
from retrieval.embeddings import ApiEmbedder, Embedder, WordEmbedder
from retrieval.incident_index import IncidentIndex
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker
from tools.redact import redact

logger = structlog.get_logger(__name__)
_MAX_SIMILAR = 3
_MAX_REMEMBERED = 1000
_TIMEOUT_SECONDS = 30


class PastIncident(BaseModel):
    incident_id: uuid.UUID
    title: str
    service: str
    created_at: datetime
    similarity: float
    cause: str
    explanation: str
    action: str | None
    action_helped: bool | None


class ServiceHistory(BaseModel):
    """What reviews of earlier incidents of the same service say."""

    causes: dict[str, int] = Field(default_factory=dict)
    actions: dict[str, ActionRecord] = Field(default_factory=dict)


class Recollection(BaseModel):
    similar: list[PastIncident] = Field(default_factory=list)
    service: ServiceHistory = Field(default_factory=ServiceHistory)
    problems: list[str] = Field(default_factory=list)


class IncidentMemory:
    def __init__(
        self,
        sessions: async_sessionmaker[AsyncSession],
        index: IncidentIndex,
        timeout_seconds: float = _TIMEOUT_SECONDS,
    ) -> None:
        self._sessions = sessions
        self._index = index
        self._timeout = timeout_seconds

    async def recall(self, incident: IncidentContext, synthesis: Synthesis) -> Recollection:
        """Never fails: an investigation is still useful without its memory."""
        result = Recollection()
        try:
            async with self._sessions() as session:
                reviews = ReviewRepository(session)
                result.service = ServiceHistory(
                    causes=dict(await reviews.count_causes(incident.service)),
                    actions=action_records(await reviews.count_actions(incident.service)),
                )
            async with asyncio.timeout(self._timeout):
                await self._learn()
                text = describe(incident.title, incident.summary, synthesis)
                # One more, because this incident may have been reviewed before.
                matches = await self._index.search(text, _MAX_SIMILAR + 1)
            result.similar = await self._load(
                [(id_, score) for id_, score in matches if id_ != incident.id][:_MAX_SIMILAR]
            )
        except Exception:
            logger.exception("recall_failed", incident_id=str(incident.id))
            result.problems.append("Past incidents could not be searched")
        return result

    async def _learn(self) -> None:
        """Add reviewed incidents that the index does not have yet."""
        async with self._sessions() as session:
            reviewed = await ReviewRepository(session).newest_ids(_MAX_REMEMBERED)
        missing = await self._index.missing(reviewed)
        if not missing:
            return
        texts = {}
        async with self._sessions() as session:
            investigations = InvestigationRepository(session)
            for incident_id in missing:
                incident = await IncidentRepository(session).get(incident_id)
                last = await investigations.last_completed(incident_id)
                steps = await investigations.steps(last.id) if last else {}
                output = steps.get("synthesis")
                synthesis = Synthesis.model_validate(output) if output else None
                texts[incident_id] = describe(incident.title, incident.summary, synthesis)
        await self._index.add(texts)
        logger.info("incidents_remembered", count=len(texts))

    async def _load(self, matches: list[tuple[uuid.UUID, float]]) -> list[PastIncident]:
        async with self._sessions() as session:
            found = await ReviewRepository(session).with_incidents([id_ for id_, _ in matches])
        # The index may know incidents that the database no longer has.
        return [_past(*found[id_], score) for id_, score in matches if id_ in found]


def describe(title: str, summary: str, synthesis: Synthesis | None) -> str:
    """What an incident looks like. The cause is left out, since a new incident has none yet."""
    signals = sorted({to_signal(item).kind for item in synthesis.evidence}) if synthesis else []
    return redact(f"{title}\n{summary[:2000]}\n{' '.join(signals)}")


def _past(incident: Incident, review: Review, similarity: float) -> PastIncident:
    return PastIncident(
        incident_id=incident.id,
        title=redact(incident.title),
        service=incident.service,
        created_at=incident.created_at,
        similarity=round(similarity, 2),
        cause=review.cause,
        explanation=redact(review.explanation),
        action=review.action,
        action_helped=review.action_helped,
    )


@asynccontextmanager
async def open_memory(
    settings: Settings, sessions: async_sessionmaker[AsyncSession]
) -> AsyncIterator[IncidentMemory]:
    async with AsyncExitStack() as stack:
        if settings.qdrant_url:
            client = AsyncQdrantClient(
                url=settings.qdrant_url,
                api_key=settings.qdrant_api_key.get_secret_value() or None,
                timeout=10,
                check_compatibility=False,
            )
        else:
            # Runs inside this process, and is filled again from the database at each start.
            client = AsyncQdrantClient(":memory:")
        stack.push_async_callback(client.close)
        embedder: Embedder = WordEmbedder()
        if settings.embedding_base_url and settings.embedding_model:
            key = settings.embedding_api_key.get_secret_value()
            http = await stack.enter_async_context(
                httpx.AsyncClient(
                    base_url=settings.embedding_base_url,
                    headers={"Authorization": f"Bearer {key}"} if key else {},
                    timeout=settings.llm_timeout_seconds,
                )
            )
            embedder = ApiEmbedder(
                http,
                model=settings.embedding_model,
                min_similarity=settings.embedding_min_similarity,
            )
        yield IncidentMemory(sessions, IncidentIndex(client, embedder))
