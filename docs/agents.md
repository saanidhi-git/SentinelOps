# Agents

The router reads the alert and picks specialists. Each specialist checks one kind of
source and returns a report.

| Agent | Looks at | Evidence it produces |
|---|---|---|
| router | the alert text | category and which specialists to use |
| metrics | Prometheus | unusual error rate, latency, traffic, CPU or memory |
| logs | Loki | the most repeated errors |
| deployment | GitHub | deployments in the 24 hours before the incident |

## How LLMs are used

Fixed rules decide what counts as evidence, so results are repeatable. An LLM only sorts
the alert into a category and writes short summaries. A summary must cite evidence ids; if
it cites one that does not exist, it is dropped and a plain summary is used. Everything
also works with no LLM.

This check catches invented sources. It does not prove every sentence is right.

## Quality

Every report says how much could be checked: `good`, `partial` or `missing`. "Nothing
unusual" and "could not check" are always kept apart.

The thresholds in `metrics_agent/rules.py` and `deployment_agent/risk.py` are starting
points that have not been tuned on real incidents.
