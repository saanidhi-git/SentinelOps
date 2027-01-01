# Approval and execution

SentinelOps never changes anything on its own. If an investigation suggests an action that a
system could carry out, the incident moves to `awaiting_approval` until a person decides.

1. `GET /approvals` lists what is waiting, with the reason and the risk of each option. If
   `SLACK_WEBHOOK_URL` is set, a message also goes to Slack.
2. `POST /approvals/{id}/approve` with `{"option": 0}` approves one option, or
   `POST /approvals/{id}/reject` turns all of them down.
3. The incident goes back to `investigating`. Check the service, then resolve the incident
   and [review it](reviews.md).

## Safeguards

- What is carried out is the stored option. The request to approve cannot change it.
- Only the first decision counts, and an action is sent at most once.
- An approval expires after `APPROVAL_MINUTES`, because the evidence gets old. It is
  withdrawn if the incident changes status or is investigated again.
- High-risk actions need an admin.
- The decision and the result are written to the audit log.

## Carrying it out

SentinelOps has no access to your servers. It sends approved actions to
`ACTION_WEBHOOK_URL`, where a system you control does the work. Without that address, the
approval is recorded as `manual` and a person does it.

```json
{"id": "...", "action": "restart_service", "parameters": {"service": "payment-api"}}
```

The actions are `rollback_deployment` (also with `undo_sha` and `environment`),
`restart_service` and `scale_out`. The receiver must:

1. Compute HMAC-SHA256 over `<X-SentinelOps-Timestamp>.<body>` with `ACTION_WEBHOOK_SECRET`
   and compare it with `X-SentinelOps-Signature`.
2. Refuse old timestamps, for example more than five minutes, and an `id` it has seen before.
3. Answer with a 2xx status once it has accepted the request.

| Status | Meaning |
|---|---|
| `accepted` | The receiver took the request. This does not prove that the action worked |
| `failed` | The receiver refused it or could not be reached. Nothing was done |
| `unknown` | No clear answer. Check the service before trying anything else |
| `sending` | Still being sent. If it stays like this, the API stopped midway: treat as `unknown` |
