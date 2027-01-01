# SentinelOps

[![CI](https://github.com/saanidhi-git/SentinelOps/actions/workflows/ci.yml/badge.svg)](https://github.com/saanidhi-git/SentinelOps/actions/workflows/ci.yml)

Multi-agent incident response platform: it takes a production alert, gathers metrics, logs and
deployment evidence, works out a likely root cause, scores the risk of a fix, and asks a human
before acting.

- **Investigates** with Prometheus, Loki and GitHub, and says so when a source does not answer
- **Explains** the likely cause with its evidence, and names the alternatives
- **Suggests** fixes with their risk. Nothing happens until a person approves
- **Remembers** what really happened in past incidents, and measures how often it was right
- **Works without an LLM**. One can be added, also a local one

On 24 [made-up incidents](docs/evaluation.md) it finds the right cause in 21. That says little about
real ones, but it shows what a change to the rules does.

## Try it with Docker

```bash
cp .env.docker.example .env.docker      # fill in the first three values
docker compose --env-file .env.docker up --build --detach
docker compose --env-file .env.docker exec api python scripts/create_admin.py admin
```

Open http://localhost:3000, sign in, and report an incident for `payment-api`.
More in [docs/deployment.md](docs/deployment.md).

## Try it without Docker

Needs [uv](https://docs.astral.sh/uv/) and Node.js 24.

```bash
uv venv --python 3.11 .venv
uv pip install -e ".[dev]"
cp .env.example .env
```

Set these in `.env` to use the made-up incidents:

```
DATABASE_URL=sqlite+aiosqlite:///./sentinelops.db
PROMETHEUS_URL=http://localhost:9099
LOKI_URL=http://localhost:9099
GITHUB_API_URL=http://localhost:9099
GITHUB_OWNER=demo
```

Activate the environment (`.venv\Scripts\activate` on Windows, `source .venv/bin/activate`
elsewhere), create an account, and start each program in its own terminal:

```bash
python scripts/create_admin.py admin
python scripts/run_demo_monitoring.py
python scripts/run_api.py
cd apps/web-dashboard && npm ci && npm run dev
```

## Built with

Python, FastAPI, LangGraph, Celery, SQLAlchemy, PostgreSQL, Redis, Qdrant, Next.js, TypeScript,
Prometheus, Grafana, Docker

## Documentation

[Architecture](docs/architecture.md) ·
[Agents](docs/agents.md) ·
[Root cause](docs/root-cause.md) ·
[Remediation](docs/remediation.md) ·
[Approvals](docs/approvals.md) ·
[Memory](docs/memory.md) ·
[Reviews](docs/reviews.md) ·
[Evaluation](docs/evaluation.md) ·
[Dashboard](docs/dashboard.md) ·
[Workflow](docs/workflow.md) ·
[Tools](docs/tools.md) ·
[LLM](docs/llm.md) ·
[Security](docs/security.md) ·
[Deployment](docs/deployment.md) ·
[Testing](docs/testing.md) ·
[Roadmap](docs/roadmap.md)

## License

[MIT](LICENSE)
