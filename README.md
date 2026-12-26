# SentinelOps

Multi-agent incident response platform: it takes a production alert, gathers
metrics, logs and deployment evidence, works out a likely root cause, scores the
risk of a fix, and asks a human before acting.

**Status:** early development. See [docs/roadmap.md](docs/roadmap.md) for what works today.

## Local setup

```bash
uv venv --python 3.11 .venv
uv pip install -e ".[dev]"
cp .env.example .env
pytest
python scripts/create_admin.py admin
uvicorn main:app --reload --app-dir apps/api-server/src
```

Then sign in at `POST /auth/login`. Interactive API docs are at `http://localhost:8000/docs`.
Roles and permissions are described in [docs/security.md](docs/security.md).

## License

[MIT](LICENSE)
