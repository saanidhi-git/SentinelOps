# Build from the top folder: docker build -f apps/api-server/Dockerfile .
FROM python:3.11-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PYTHONPATH=/app/apps/api-server/src
WORKDIR /app

# The libraries change rarely, so they get their own layer.
COPY pyproject.toml README.md ./
RUN mkdir -p apps/api-server/src && pip install --no-cache-dir -e .

COPY apps/api-server/src apps/api-server/src
COPY apps/api-server/migrations apps/api-server/migrations
COPY apps/api-server/alembic.ini apps/api-server/
COPY configs configs
COPY scripts scripts

RUN useradd --no-create-home sentinelops
USER sentinelops
EXPOSE 8000
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
