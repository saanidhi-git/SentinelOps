# Running everything with Docker

Needs Docker with Compose, about 10 GB of free disk space and 4 GB of memory for Docker.

```bash
cp .env.docker.example .env.docker      # then fill in the first three values
docker compose --env-file .env.docker up --build --detach
docker compose --env-file .env.docker exec api python scripts/create_admin.py admin
```

| Address | What |
| --- | --- |
| http://localhost:3000 | dashboard; sign in with the account you just made |
| http://localhost:8000/docs | API |
| http://localhost:3001 | Grafana; user `admin`, password `GRAFANA_PASSWORD` |
| http://localhost:9090 | Prometheus |

Report an incident for `payment-api` to see a complete example. Until you set `PROMETHEUS_URL`,
`LOKI_URL` and `GITHUB_API_URL`, a stand-in answers with [made-up incidents](evaluation.md).

`docker compose --env-file .env.docker down` stops everything. Adding `--volumes` also **deletes
the data**.

## On a server

- All ports are open to the same computer only. Put a proxy with HTTPS in front of the dashboard.
  Without HTTPS, passwords travel unprotected.
- Do not publish port 8000 or 9090. `/metrics` has no login.
- Back up the PostgreSQL volume. Changing `POSTGRES_PASSWORD` later does not change the password
  inside an existing database.
- `API_RATE_LIMIT` in `docker-compose.yml` is higher than usual, because all users of the
  dashboard share one address.

## Changing the tables

In production the tables are made by migrations, which the `migrate` service runs before the API
starts. After changing a model:

```bash
alembic -c apps/api-server/alembic.ini upgrade head
alembic -c apps/api-server/alembic.ini revision --autogenerate --rev-id 0002 -m "what changed"
```

Read the new file before you commit it: a renamed column looks like a deleted and a new one.
A test fails if models and migrations differ. The commands use `DATABASE_URL` from `.env`; a
database that the development mode already filled with tables has to be a fresh one instead.

## Watching SentinelOps itself

`GET /metrics` has numbers in the Prometheus format: requests, answer times, incidents by status
and decisions that are waiting. Grafana shows them on the dashboard "SentinelOps". The worker has
no metrics of its own yet.

## How this is tested

The `docker` job on GitHub starts this whole stack for every pull request and runs
`scripts/smoke_test.py`, which reports, investigates, approves and reviews an incident through the
dashboard.
