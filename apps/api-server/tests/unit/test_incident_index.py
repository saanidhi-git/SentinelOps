"""Uses the Qdrant that runs inside the process. A real server is tested in integration."""

import uuid

import pytest
from index_checks import check_index
from qdrant_client import AsyncQdrantClient
from retrieval.embeddings import WordEmbedder
from retrieval.incident_index import IncidentIndex


@pytest.fixture
async def client():
    qdrant = AsyncQdrantClient(":memory:")
    yield qdrant
    await qdrant.close()


async def test_index(client):
    await check_index(IncidentIndex(client, WordEmbedder()))


async def test_models_do_not_share_vectors(client):
    class Other(WordEmbedder):
        name = "org/other:v1"
        size = 8

    known = uuid.uuid4()
    await IncidentIndex(client, WordEmbedder()).add({known: "disk full"})
    other = IncidentIndex(client, Other())
    assert await other.missing([known]) == [known]
    await other.add({known: "disk full"})
    assert await other.missing([known]) == []


async def test_collection_created_by_someone_else_meanwhile(client, monkeypatch):
    create = client.create_collection

    async def too_late(*args, **kwargs):
        await create(*args, **kwargs)
        raise RuntimeError("already exists")

    monkeypatch.setattr(client, "create_collection", too_late)
    index = IncidentIndex(client, WordEmbedder())
    known = uuid.uuid4()
    await index.add({known: "disk full"})
    assert await index.missing([known]) == []
