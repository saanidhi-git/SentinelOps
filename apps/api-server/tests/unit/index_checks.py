"""What every Qdrant must do, whether it runs inside the process or as a server."""

import uuid

from retrieval.incident_index import IncidentIndex


async def check_index(index: IncidentIndex) -> None:
    disk, payment, unknown = (uuid.uuid4() for _ in range(3))
    assert await index.missing([]) == []
    assert await index.missing([disk]) == [disk]
    assert await index.search("disk", limit=3) == []

    await index.add({disk: "Search disk full", payment: "Payment errors after deployment"})
    await index.add({disk: "Search disk full"})
    assert await index.missing([disk, unknown, payment]) == [unknown]

    [(found, score)] = await index.search("disk full again", limit=3)
    assert found == disk
    assert 0.5 < score <= 1
    [(_, same)] = await index.search("Search disk full", limit=3)
    assert 0.99 < same <= 1
    assert len(await index.search("disk full deployment errors", limit=1)) == 1

    # More than one batch.
    await index.add({uuid.uuid4(): f"queue number{n}" for n in range(70)})
    assert len(await index.search("queue", limit=100)) == 70
