# Architecture

```mermaid
flowchart LR
    person([Person]) --> dashboard[Dashboard<br>Next.js]
    alert([Alert]) --> api
    dashboard --> api[API<br>FastAPI]
    api --> db[(PostgreSQL)]
    api -- queue --> redis[(Redis)]
    redis --> worker[Worker<br>Celery]
    worker --> workflow[Investigation<br>LangGraph]
    workflow --> db
    workflow -- reads --> sources[Prometheus<br>Loki<br>GitHub]
    workflow -- similar incidents --> qdrant[(Qdrant)]
    workflow -. optional .-> llm[LLM]
    workflow -- decision needed --> slack[Slack]
    api -- approved action --> hook[Your automation]
```

## One incident, step by step

1. An alert or a person creates the incident. Someone starts the investigation.
2. The agents collect logs, metrics and deployments. See [agents](agents.md).
3. Rules turn this into evidence and rank the possible causes. See [root cause](root-cause.md).
4. Past incidents that look alike are added. See [memory](memory.md).
5. Fixes are suggested, each with a risk. See [remediation](remediation.md).
6. A person approves one or none. Only then is anything sent. See [approvals](approvals.md).
7. After the incident, a person writes down the real cause, which helps the next
   investigation. See [reviews](reviews.md).

## Decisions behind it

- **Rules decide, the LLM only sorts and summarises.** The same evidence always gives the same
  result, and everything works without an LLM.
- **"Unknown" is not "fine".** If a source does not answer, the result says so and the confidence
  drops.
- **Nothing changes production without a person.** SentinelOps itself only sends a signed request;
  your own automation carries it out.
- **PostgreSQL holds the truth.** Redis only holds the queue, and Qdrant can be filled again from
  the database.

## Folders

| Folder | What is in it |
| --- | --- |
| `apps/api-server/src/api` | routes, request and response formats |
| `apps/api-server/src/core` | settings, security, logging, metrics |
| `apps/api-server/src/db` | tables and queries |
| `apps/api-server/src/tools` | Prometheus, Loki, GitHub and Slack |
| `apps/api-server/src/agents` | the steps of an investigation |
| `apps/api-server/src/orchestration` | the order of the steps, saving, approvals |
| `apps/api-server/src/simulation`, `evaluation` | made-up incidents and scoring |
| `apps/api-server/migrations` | changes to the database tables |
| `apps/web-dashboard` | the dashboard |
| `configs` | services, scenarios |
| `infrastructure` | Prometheus and Grafana settings |
| `scripts` | commands for people |
