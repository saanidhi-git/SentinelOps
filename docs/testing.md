# Testing

| Tests | What they use | When they run |
|---|---|---|
| `tests/unit` | SQLite and fake services | everywhere, with `pytest` |
| `tests/integration` | a real PostgreSQL and Redis, and a real Celery worker | in GitHub Actions, or locally when both URLs are set |

To run the integration tests yourself:

```bash
export TEST_POSTGRES_URL=postgresql+psycopg://user:password@localhost:5432/sentinelops_test
export TEST_REDIS_URL=redis://localhost:6379/0
pytest apps/api-server/tests/integration
```

They delete everything in that database, so its name must end in `_test`.

## Not covered by a real service yet

Prometheus, Loki, Slack and LLM providers are replaced by fakes in all tests.
