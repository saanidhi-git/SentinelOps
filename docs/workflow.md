# Investigation workflow

```
router -> metrics, logs, deployment (side by side) -> synthesis
```

1. `POST /incidents/{id}/investigations` queues an investigation and answers at once.
2. LangGraph runs the steps. Each result is saved to the database when it is ready.
3. `GET /investigations/{id}` shows the status and the results so far.

An incident has at most one unfinished investigation. If the process running it dies, start
it again once its time limit plus one minute has passed: finished steps are reused.

## Where it runs

| `INVESTIGATION_RUNNER` | Use it for |
|---|---|
| `inline` (default) | local work and small setups; needs nothing else |
| `celery` | separate workers, connected through Redis |

Start a worker with:

```bash
cd apps/api-server/src
celery -A workers.celery_app worker --loglevel=info
```

Add `--pool=solo` on Windows. Run it with the same settings as the API.

## Not there yet

The result is a ranked list of evidence, not a root cause. Root cause analysis is the next
milestone. Investigations are started by a person, not automatically by an alert.
