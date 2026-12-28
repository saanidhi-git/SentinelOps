# Reviews and postmortems

An investigation only suspects a cause. After the incident is resolved, a person can say what
really happened:

```
PUT /incidents/{id}/review
{"cause": "change", "explanation": "The new timeout was too short.", "action_helped": true}
```

- `cause` is one of the causes SentinelOps can name (`change`, `traffic_rise`, `cpu`, `memory`,
  `out_of_memory`, `disk_full`, `network`, `connection`, `timeout`, `access_denied`,
  `other_error`), or `something_else`, or `not_found`. Symptoms such as `errors` are refused.
- `action_helped` is about the last action that was approved. Leave it out if nobody knows.
- Sending a review again replaces the earlier one. Every change is in the audit log.

Each review is compared with the last completed investigation:

| Assessment | Meaning |
|---|---|
| `correct` | The suspected cause was the real one |
| `wrong` | Something else was the cause |
| `missed` | There was a cause, but the investigation named none |
| `unclear` | Nobody found the cause |

`GET /reviews/accuracy` counts these for each verdict, and how often each action helped. A
few reviews say little, so look at the counts before trusting a percentage.

## Postmortem

`GET /incidents/{id}/postmortem` returns a write-up as Markdown: timeline, evidence, suspected
and confirmed cause, and actions. It is put together from stored facts without an LLM, so
nothing in it is made up. It does not name people, and it does not say how to prevent the
incident next time: that part is yours to write.
