"""The in-process Qdrant is a separate implementation, so the real server is checked too."""

import asyncio
import uuid

import pytest
from index_checks import check_index
from qdrant_client import AsyncQdrantClient
from retrieval.embeddings import WordEmbedder
from retrieval.incident_index import IncidentIndex


@pytest.fixture
async def index(qdrant_url):
    class OwnCollection(WordEmbedder):
        name = f"test-{uuid.uuid4()}"

    client = AsyncQdrantClient(url=qdrant_url, check_compatibility=False)
    yield IncidentIndex(client, OwnCollection())
    await client.delete_collection(f"incidents-{OwnCollection.name}")
    await client.close()


async def test_index(index):
    await check_index(index)


async def test_workers_starting_together(index):
    ids = [uuid.uuid4() for _ in range(5)]
    await asyncio.gather(*(index.add({incident_id: "disk full"}) for incident_id in ids))
    assert await index.missing(ids) == []
