# Provider Validation Quickstart

The default automated suite uses the fake provider and local/in-process HTTP transport.
It does not call Ollama or OpenRouter and requires no internet, provider credentials,
local model, or paid usage while tests run. Real provider smoke tests are separate and
both are required for full feature acceptance.

## Prerequisites

- Docker Compose for the existing PostgreSQL service, or a local PostgreSQL instance.
- The backend test dependencies installed (`python -m pip install -e '.[test]'`).
- For browser E2E, Playwright Chromium installed (`python -m playwright install chromium`).
- For real Ollama smoke: a reachable Ollama service and the configured model already
  available there.
- For real OpenRouter smoke: internet access, a valid server-side API key, and a model
  available to that key. Usage may incur provider charges.

## Run Deterministic Automated Tests

From the repository root, start PostgreSQL and create the dedicated test database if
needed:

```sh
docker compose up -d postgres
# Run the next command once; omit it if the dedicated database already exists.
docker compose exec -T postgres createdb -U app whatsapp_ai_test
```

From `backend/`, point both the test fixtures and application settings used in tests at
the dedicated database, apply migrations, and run the suite:

```sh
export TEST_DATABASE_URL='postgresql+psycopg://app:app@localhost:5432/whatsapp_ai_test'
export DATABASE_URL="$TEST_DATABASE_URL"
export LLM_PROVIDER=fake
alembic upgrade head
python -m pytest
```

The fixture rejects a database whose name does not end in `_test`. The suite must use
fake providers or in-process HTTP transport for provider tests. It must not read a real
provider key, require a model service, or make external HTTP requests. Expected result:
unit, provider-contract, API, PostgreSQL integration, evaluation, and browser E2E tests
pass using deterministic replies.

## Run a Real Ollama Smoke Test

1. Ensure the configured Ollama service is reachable from the application runtime and
   the configured `OLLAMA_MODEL` is already available. Do not download a model as part
   of the automated test suite.
2. In the server environment (or local ignored `.env` used by Compose), set
   `LLM_PROVIDER=ollama`, `OLLAMA_BASE_URL` to the reachable service URL, and
   `OLLAMA_MODEL` to the available model. Keep `LLM_TIMEOUT_SECONDS=30`.
3. From the repository root, start/restart the application using the configured
   environment:

   ```sh
   docker compose up --build -d api
   ```

4. Open the local chat UI, select a demo identity, start a conversation, send a simple
   text message, and confirm a non-empty answer appears. Reload or reopen the
   conversation and confirm the user message and assistant answer remain persisted in
   order. Confirm another identity cannot access that conversation. Inspect application
   diagnostics for the absence of credentials and message content.
5. Record the date, non-sensitive model/base-URL description, steps, observed result,
   and relevant request/conversation identifiers (if available) in the results table
   below. Do not record prompts, generated text, or secrets unless the project owner
   explicitly needs a sanitized test fixture.

## Run a Real OpenRouter Smoke Test

1. Ensure the server runtime has network access and a valid model identifier.
2. Supply `OPENROUTER_API_KEY` through a protected server environment or enter it
   directly in the local ignored `.env` using a text editor. Do not place the key in a
   shell command, command transcript, browser setting, repository file, or this
   document. Set `LLM_PROVIDER=openrouter`, `OPENROUTER_BASE_URL`,
   `OPENROUTER_MODEL`, and `LLM_TIMEOUT_SECONDS=30`. Confirm only whether the key is
   present; do not print its value or run `docker compose config`, which can display
   resolved environment values.
3. After explicitly authorizing a live request that may incur usage charges, from the
   repository root, start/restart the application using the configured environment:

   ```sh
   docker compose up --build -d api
   ```

4. Open the local chat UI, select a demo identity, start a conversation, send a simple
   text message, and confirm a non-empty answer appears. Reload or reopen the
   conversation and confirm the user message and assistant answer remain persisted in
   order. Confirm another identity cannot access that conversation. Confirm the key is
   absent from UI, API output, and application diagnostics.
5. Record the date, non-sensitive model/base-URL description, steps, observed result,
   and relevant request/conversation identifiers (if available) in the results table.
   Never record the key or Authorization header.

If a provider is unavailable, record the attempted setup and observed failure without
claiming a pass. That provider's smoke test remains pending; deterministic tests can
still run and pass. Full feature acceptance remains pending until both providers have
an observed passing smoke result.

## Results Observed

Execution on **2026-12-22** used the dedicated `whatsapp_ai_test` database for all
database-backed automated tests. `DATABASE_URL` and `TEST_DATABASE_URL` both pointed to
that database, and `LLM_PROVIDER=fake`. No paid provider API was used by the automated
suite.

The inherited reliability regression command was run from `backend/` with the same
database/provider settings and `PLAYWRIGHT_BROWSERS_PATH=/tmp/whatsapp-playwright-browsers`:

```sh
uv run --project . --no-sync -- python -m pytest \
  tests/api/test_conversation_api.py \
  tests/api/test_conversation_concurrency.py \
  tests/api/test_provider_failures.py \
  tests/integration/test_conversation_ownership.py \
  tests/integration/test_conversation_lock.py \
  tests/e2e/test_chat_flow.py \
  tests/e2e/test_multi_process_concurrency.py -q -p no:cacheprovider
```

Observed result: **16 passed**, including browser E2E, cross-process lock, session-loss
late-reply discard, provider failure/timeout, ownership, and history. One
`StarletteDeprecationWarning` reported the current `httpx` integration with
`starlette.testclient`; it did not fail the suite.

After replacing the immediate lock-reacquisition attempt with
`pg_terminate_backend(pid, 5000)` and asserting that PostgreSQL reported termination,
the session-loss test passed **20 consecutive runs** against `whatsapp_ai_test`. The
bounded PostgreSQL wait provides synchronization; the test adds no arbitrary sleep and
retains the late-reply discard and history assertions.

The dedicated test database was migrated and the complete deterministic suite was run
from `backend/` with the same environment settings:

```sh
uv run --project . --no-sync -- alembic upgrade head
uv run --project . --no-sync -- python -m pytest -q -p no:cacheprovider
```

Observed result after the provider-latency instrumentation change: **65 passed**, with the same
non-failing Starlette deprecation warning.
The provider HTTP tests use scripted in-process responses, and application tests use the
fake provider. The automated run did not require provider credentials, an Ollama model,
or paid usage.

| Validation | Date | Result |
|---|---|---|
| Feature 001 reliability regressions | 2026-12-22 | Passed: 16 tests in the regression run; the corrected session-loss test then passed 20 consecutive runs. One non-failing Starlette deprecation warning. |
| Provider latency metric tests | 2026-12-22 | Passed: 2 deterministic unit tests verify elapsed milliseconds on success/failure and absence of response or credential content in the event. |
| Deterministic automated suite | 2026-12-22 | Passed: 65 tests against `whatsapp_ai_test` with `LLM_PROVIDER=fake`; one non-failing Starlette deprecation warning. |
| Real Ollama smoke test | 2026-12-22 | Passed through the browser UI after a local cold-start warm-up. API returned 201; non-empty assistant response persisted as `user,assistant`, survived UI reload, and was inaccessible to the other demo identity (API 404; absent from its UI list). Conversation ID: `d9bab9e4-d5f8-45a4-8422-621b0a90dc5b`. Generated text was not recorded. |
| Real OpenRouter smoke test | 2026-12-22 | Passed with one authorized UI turn using `openai/gpt-4o-mini`. API returned 201; non-empty assistant reply persisted as `user,assistant`, survived UI reload, and was inaccessible to the other demo identity (API 404; absent from its UI list). The configured credential was absent from the API history response, UI text, and recent API logs. Conversation ID: `6aa32678-8b38-4cda-885a-310c877ad6b4`. Generated text and credential were not recorded. |

The OpenRouter key was configured only in the ignored local `.env` (file mode `0600`)
and was never printed. The running API received it server-side. Exactly one OpenRouter
turn was sent for this smoke; follow-up checks only read the stored history, browser
view, and application logs. No additional provider calls were made.

For Ollama container routing, `172.17.0.1` was confirmed as both the address resolved
by Compose `host-gateway` and the host `docker0` bridge address. The `api` service maps
`host.docker.internal` to `host-gateway`. Ollama is bound to `172.17.0.1:11434`, only on
the Docker bridge, rather than all host interfaces. The container fetched `/api/tags`
and confirmed the configured `llama3.2:1b` model was available.

After the Compose mapping was confirmed, the local ignored `.env` was updated while
preserving other entries to select `LLM_PROVIDER=ollama`,
`OLLAMA_BASE_URL=http://host.docker.internal:11434`, and the installed
`OLLAMA_MODEL=llama3.2:1b`. The API container was rebuilt/recreated and reported
`healthy`; its non-secret runtime settings matched those values. The first application
turn returned 504 because the cold model load took longer than the configured 30-second
LLM timeout; the user message remained persisted without an assistant message. A local
warm-up was then used only to finish model loading. The subsequent UI turn completed
with 201 and passed the persistence, reload, and cross-identity checks recorded above.
The warm-up was not counted as the smoke test.

The deterministic suite and both required live provider smoke tests passed with their
observed results recorded above. Full feature acceptance criteria are satisfied.
