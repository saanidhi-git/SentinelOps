# Telemetry tools

Agents gather evidence through a tool registry. It checks arguments, applies a time
limit, and turns every failure into a result, so one broken service cannot stop an
investigation.

| Tool | Source | Needs | Changes something |
|---|---|---|---|
| `get_service_metric` | Prometheus | `PROMETHEUS_URL` | no |
| `search_logs` | Loki | `LOKI_URL` | no |
| `get_recent_deployments` | GitHub | `GITHUB_OWNER` | no |
| `get_commit_changes` | GitHub | `GITHUB_OWNER` | no |
| `notify_slack` | Slack | `SLACK_WEBHOOK_URL` | yes |

Tools that change something are hidden from agents and refuse to run unless the caller
passes `allow_writes=True`.

## What your services must provide

- **Prometheus:** a `service` label on `http_requests_total` (with `status`),
  `http_request_duration_seconds_bucket`, `process_cpu_seconds_total` and
  `process_resident_memory_bytes`.
- **Loki:** a `service` label on every log stream.
- **GitHub:** a repository with the same name as the service, using GitHub deployments.

## Safety

- Agents choose from fixed metrics and never write PromQL or LogQL themselves.
- Common secret formats and email addresses are hidden in logs and commits. This is
  pattern matching, so unusual secrets can still get through.
