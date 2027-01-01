# Testing

| Tests | What they use | When they run |
|---|---|---|
| `tests/unit` | SQLite and fake services | everywhere, with `pytest` |
| `tests/integration` | real PostgreSQL, Redis and Qdrant servers, and a real Celery worker | in GitHub Actions, or locally when their URLs are set |

To run the integration tests yourself:

```bash
export TEST_POSTGRES_URL=postgresql+psycopg://user:password@localhost:5432/sentinelops_test
export TEST_REDIS_URL=redis://localhost:6379/0
export TEST_QDRANT_URL=http://localhost:6333
pytest apps/api-server/tests/integration
```

They delete everything in that database, so its name must end in `_test`. In Qdrant they only
touch a collection of their own.

The dashboard has its own tests: `npm test` in `apps/web-dashboard`.

`scripts/smoke_test.py` walks through a whole incident in a running system. GitHub Actions runs it
against the complete Docker setup; see [deployment](deployment.md).

## Not covered by a real service yet

Prometheus, Loki, Slack and LLM providers are replaced by fakes in all tests.
