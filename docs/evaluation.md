# Evaluation

How often does an investigation name the right cause? There are two ways to find out.

## Made-up incidents

```bash
python scripts/evaluate.py          # rules only, always the same result
python scripts/evaluate.py --llm    # also asks the LLM providers from .env
```

`configs/scenarios.yaml` describes 24 incidents with a known cause. They go through the real
tools, agents and workflow. Only Prometheus, Loki and GitHub are replaced, by a stand-in that
answers in their formats.

| Method | Right |
|---|---|
| SentinelOps, rules only | 21 of 24 (88%) |
| Always blaming the newest deployment | 16 of 24 (67%) |

**Read these numbers with care.** The same people wrote the rules and the incidents, so real
incidents will be harder. The numbers are good for comparing two versions of the rules, not
for predicting how often SentinelOps is right in your company.

### What it gets wrong today

- **A harmless deployment shortly before something else breaks** (2 cases). The deployment is
  blamed, because it could explain everything. The changed files are not yet used to tell that,
  for example, a stylesheet cannot break a database connection.
- **A known problem in unknown words** (1 case). `ENOSPC` means a full disk, but the rules do
  not know the word and call it an application error.

All three were called "likely", so "likely" is not a guarantee. A test fails if a change to
the rules makes any other scenario go wrong.

## Your own incidents

```bash
python scripts/replay.py
```

This asks today's rules about every [reviewed](reviews.md) incident, using the evidence that
was stored back then, and compares the answers with the reviews. Run it after changing the
rules. It changes nothing in the database.

## Demo data

```bash
python scripts/run_demo_monitoring.py
```

This serves the made-up incidents on port 9099, so you can try SentinelOps without real
monitoring. Start the API with these settings:

```bash
PROMETHEUS_URL=http://localhost:9099
LOKI_URL=http://localhost:9099
GITHUB_API_URL=http://localhost:9099
GITHUB_OWNER=demo
```

Then send an alert for a service from `configs/scenarios.yaml`, for example `payment-api`.
