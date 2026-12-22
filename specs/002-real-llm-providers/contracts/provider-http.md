# Outbound Provider HTTP Contract

This contract describes the server-side outbound requests used by the provider
adapters. It does not change the public conversation API described by feature 001.
Requests are non-streaming. Providers receive only the selected conversation's
authorized, chronologically ordered text messages.

## Common behavior

- Use the configured base URL, model, and the existing 30-second timeout.
- Do not retry automatically.
- Treat non-success HTTP status, transport failure, timeout, malformed JSON/shape, and
  missing or empty assistant content as a provider failure.
- Convert failures to the existing safe application error contract. Do not return or
  log provider bodies, user prompts, generated content on failure, or credentials.
- Persist an assistant message only after the application validates non-empty text and
  still owns the original protected turn connection.

## Ollama

**Request**

```http
POST {OLLAMA_BASE_URL}/api/chat
Content-Type: application/json
```

```json
{
  "model": "{OLLAMA_MODEL}",
  "messages": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ],
  "stream": false
}
```

**Successful response requirements**

- HTTP success.
- JSON object contains `message.role == "assistant"` and string `message.content`.
- Completed non-streaming response (`done == true`).
- Content is non-empty after application validation.

Model-not-found, service-unavailable/overloaded, malformed, empty, and timeout cases
map to safe provider failures. The adapter does not expose response body details.

## OpenRouter

**Request**

```http
POST {OPENROUTER_BASE_URL}/chat/completions
Authorization: Bearer {OPENROUTER_API_KEY}
Content-Type: application/json
```

```json
{
  "model": "{OPENROUTER_MODEL}",
  "messages": [
    {"role": "user", "content": "..."},
    {"role": "assistant", "content": "..."}
  ],
  "stream": false
}
```

**Successful response requirements**

- HTTP success.
- JSON object contains a first choice with `message.role == "assistant"` and string
  `message.content`.
- Content is non-empty after application validation.

An absent/rejected key, insufficient quota, unavailable model, rate limit, service
failure, malformed response, empty content, and timeout map to safe provider failures.
An absent key is detected when a turn attempts provider generation, not by exposing
configuration details in an API response or by preventing the app from starting.

## Test and smoke evidence

Automated contract tests substitute an in-process HTTP transport and require no network
or credential. Live smoke tests use real services separately; procedures and only
non-sensitive observed results are recorded in [../quickstart.md](../quickstart.md).
