"""Find similar incidents with Qdrant.

The database stays the source of truth. Qdrant holds only ids and vectors, and whatever is
missing there is added again, so it can be emptied at any time.
"""

import re
import uuid

from qdrant_client import AsyncQdrantClient
from qdrant_client.models import Distance, PointStruct, VectorParams

from retrieval.embeddings import Embedder

_BATCH = 64


class IncidentIndex:
    def __init__(self, client: AsyncQdrantClient, embedder: Embedder) -> None:
        self._client = client
        self._embedder = embedder
        # Vectors of different models cannot be compared, so each model has its own collection.
        self._collection = "incidents-" + re.sub(r"[^\w-]+", "-", embedder.name)

    async def missing(self, incident_ids: list[uuid.UUID]) -> list[uuid.UUID]:
        if not incident_ids or not await self._client.collection_exists(self._collection):
            return incident_ids
        found = await self._client.retrieve(
            self._collection, ids=[str(i) for i in incident_ids], with_payload=False
        )
        known = {uuid.UUID(str(record.id)) for record in found}
        return [incident_id for incident_id in incident_ids if incident_id not in known]

    async def add(self, texts: dict[uuid.UUID, str]) -> None:
        items = list(texts.items())
        for start in range(0, len(items), _BATCH):
            batch = items[start : start + _BATCH]
            vectors = await self._embedder.embed([text for _, text in batch])
            await self._create_collection(len(vectors[0]))
            await self._client.upsert(
                self._collection,
                points=[
                    PointStruct(id=str(incident_id), vector=vector, payload={})
                    for (incident_id, _), vector in zip(batch, vectors, strict=True)
                ],
            )

    async def search(self, text: str, limit: int) -> list[tuple[uuid.UUID, float]]:
        """Ids and similarity from 0 to 1, most similar first."""
        if not await self._client.collection_exists(self._collection):
            return []
        [vector] = await self._embedder.embed([text])
        answer = await self._client.query_points(
            self._collection,
            query=vector,
            limit=limit,
            score_threshold=self._embedder.min_similarity,
            with_payload=False,
        )
        return [(uuid.UUID(str(point.id)), min(point.score, 1.0)) for point in answer.points]

    async def _create_collection(self, size: int) -> None:
        if await self._client.collection_exists(self._collection):
            return
        try:
            await self._client.create_collection(
                self._collection,
                vectors_config=VectorParams(size=size, distance=Distance.COSINE),
            )
        except Exception:
            # Another worker may have created it at the same moment.
            if not await self._client.collection_exists(self._collection):
                raise
