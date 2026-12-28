# Incident memory

Every investigation also has a `memory` step that answers two questions:

- **Have we seen this before?** Up to three similar incidents, with their real cause, the
  explanation, and whether the action helped.
- **What usually goes wrong with this service?** How often each cause was confirmed, and how
  often each action helped.

Only incidents with a [review](reviews.md) are remembered, because an unconfirmed suspicion
would repeat old mistakes. Without reviews the memory stays empty.

Memory is there for the person who decides. It does not change the root cause, the risk or the
suggested actions: a similar title does not prove a similar cause.

## How it searches

The title, the summary and the kinds of evidence of an incident are turned into a vector, and
Qdrant finds the nearest ones. The cause is left out, since a new incident has none yet.

| Setting | Empty | Set |
|---|---|---|
| `QDRANT_URL` | Qdrant runs inside the process and is filled again at each start | a shared Qdrant server |
| `EMBEDDING_BASE_URL`, `EMBEDDING_MODEL` | compares shared words, offline | compares meaning, with any OpenAI-compatible API |

Secrets are removed before text is sent to an embeddings API. With such an API and Celery
workers, use a Qdrant server: otherwise every investigation computes all vectors again.

The database stays the source of truth. Qdrant holds only ids and vectors, and missing ones are
added at the next investigation, so a lost Qdrant server costs nothing but time.

## Limits

- `EMBEDDING_MODEL` must be an embedding model, such as `nomic-embed-text`. Chat models such as
  `llama3.2` refuse. The investigation then goes on and says that the search failed.
- Comparing words misses incidents that are described differently.
- `EMBEDDING_MIN_SIMILARITY` depends on the model. The default is a guess; check it with your own
  incidents.
- The newest 1000 reviewed incidents are remembered. Older ones may still be found if the
  Qdrant server already has them.
