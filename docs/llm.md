# LLM layer

Agents call `ResilientLLMClient`. Answers are always checked against a Pydantic model.

1. A recent answer to the same question is reused.
2. Providers are tried in order: primary, secondary, local. Any service with an
   OpenAI-compatible API works.
3. A provider that fails 3 times in a row is skipped for 30 seconds, then tested with
   one call.
4. If none works, incidents are sorted by built-in keyword rules, with lower confidence.

| Mode | Meaning |
|---|---|
| normal | the preferred provider works |
| degraded | only a backup works |
| safe | no provider works, built-in rules are used |

No key is needed to run the project: with nothing configured it stays in safe mode.
For a free local setup, install Ollama and set:

```
LLM_LOCAL_BASE_URL=http://localhost:11434/v1
LLM_LOCAL_MODEL=llama3.2
```

## Limits

- The cache and failure counts are kept per process.
- Alert text is marked as untrusted in prompts. That makes prompt injection harder but
  not impossible, so an LLM answer alone must never trigger a change.
