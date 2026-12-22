# Quickstart: Chat inteligente com histórico de conversas

This guide describes the planned local validation flow. It is not an implementation
script and assumes the artifacts in this plan have been implemented.

## Prerequisites

- Docker Engine and Docker Compose plugin
- Python 3.12 for local tooling and dependency management
- A browser for the simulator
- Optional: Ollama installed and running with a chat model pulled
- Optional: an OpenRouter API key for a manual provider smoke test

Automated tests use the fake provider and do not require either optional provider or a
paid API key.

## Dedicated Test Database

Tests must use a database whose name ends in `_test`; the test fixtures reject a
`TEST_DATABASE_URL` that points to another database name. From the repository root,
create the dedicated database once:

```sh
docker compose up -d postgres
docker compose exec -T postgres createdb -U app whatsapp_ai_test
```

If it already exists, `createdb` reports that fact; keep using the existing test
database. From `backend/`, set both variables to the test database before migrations or
tests:

```sh
export TEST_DATABASE_URL='postgresql+psycopg://app:app@localhost:5432/whatsapp_ai_test'
export DATABASE_URL="$TEST_DATABASE_URL"
```

The Compose application continues to use `whatsapp_ai`. Integration, API, evaluation,
and E2E tests use `whatsapp_ai_test`; the fixture blocks an accidental test URL whose
database name does not end in `_test`.

## Start the Local Application

From the repository root:

```sh
cp .env.example .env
docker compose up --build
```

The application applies Alembic migrations before serving requests, seeds the fixed
demo identities idempotently, and serves the browser simulator and API. Open the local
address printed by the application startup output. The API contract is documented in
[contracts/openapi.yaml](./contracts/openapi.yaml).

For the default reproducible flow, configure the fake provider. For optional local
provider checks, configure the server-side provider selection for Ollama or OpenRouter;
never place provider credentials in browser configuration.

Configure SQLAlchemy's per-process `pool_size`, `max_overflow`, and `pool_timeout` using
the database settings in `.env.example`. One active turn holds one connection for the
lock, user message transaction, provider wait, assistant message transaction, and unlock; the short
message transactions reuse that connection. A configuration of `pool_size=1` and
`max_overflow=0` is sufficient for one active turn and is covered by an integration test.
Increase capacity only when the local deployment needs more simultaneous turns, and keep
the sum of capacities across API processes within PostgreSQL's connection budget. The
pool limits parallel turns; it does not change the per-conversation `409` behavior.

## Validate the Main Flow

1. Select demo user A and create a conversation.
2. Send a valid text message and confirm the UI shows both the user message and the
   fake assistant response.
3. Send a follow-up and confirm the new response belongs to the same conversation.
4. Create another conversation and confirm its history is independent.
5. Switch to demo user B and confirm user A's conversations are not visible or
   accessible by direct ID.
6. Close and reopen the page, select user A, and confirm the saved conversation and
   ordered history remain available.
7. Submit blank text and text exceeding 4,000 characters; confirm rejection and no
   history change.
8. Configure the fake provider to fail and to simulate a timeout; confirm a clear error,
   a retained user message, and no assistant reply for the failed turn. The automated
   fake returns a timeout signal immediately instead of sleeping for 30 seconds.
9. Start a fake-provider turn configured with a deterministic delay in one conversation.
   Poll PostgreSQL until its advisory lock is visible, then submit another request for
   that conversation and confirm `409 Conflict` and no history change from the rejected
   request.
10. Start delayed turns for two different conversations and confirm both advisory locks
    are held concurrently. Repeat a same-conversation request after success, error, and
    timeout to confirm the database lock was released each time.

## Automated Validation

With the local dependencies available:

```sh
docker compose up -d postgres
docker compose exec -T postgres createdb -U app whatsapp_ai_test
cd backend
python -m pip install -e '.[test]'
python -m playwright install chromium
export TEST_DATABASE_URL='postgresql+psycopg://app:app@localhost:5432/whatsapp_ai_test'
export DATABASE_URL="$TEST_DATABASE_URL"
alembic upgrade head
alembic current
python -m app.seed_cli
python -m app.seed_cli
cd ..
docker compose exec -T postgres psql -U app -d whatsapp_ai_test -c "SELECT count(*) FROM demo_users WHERE id IN ('11111111-1111-4111-8111-111111111111', '22222222-2222-4222-8222-222222222222');"
cd backend
python -m pytest tests/unit
python -m pytest tests/integration tests/api
python -m playwright install chromium
python -m pytest tests/e2e
python -m pytest tests/evaluation
```

Expected outcomes:

- Unit tests validate message rules, ownership decisions, provider result validation,
  and failure mapping without external services.
- AI evaluation checks use a small fixed conversation set to verify non-empty usable
  replies, continuity from the selected conversation, and absence of cross-user context.
  The fake runs deterministically; checks against Ollama are optional and local.
- Integration tests apply migrations against PostgreSQL and verify persistence,
  sequence constraints, and owner-scoped repository behavior.
- API tests verify request validation, success responses, safe `404` behavior, provider
  failures, the `turn_session_lost` response, and the 30-second timeout mapping using
  the fake provider and controlled PostgreSQL session termination.
- Browser E2E tests cover create/send/continue, switching demo identity, reload and
  resume, invalid text, provider failure, and the complete US1 happy path.
- PostgreSQL lock integration tests use independent connections to verify that a
  conversation lock is shared across application processes, distinct conversations
  remain independently lockable, and cleanup allows a later turn after success, error,
  and timeout. A multi-process E2E test runs two API processes against the same
  PostgreSQL database; API concurrency tests verify `409` and unchanged history.
- Session-loss tests terminate the lock-owning PostgreSQL backend while the fake
  provider is delayed. They verify that another process can acquire the lock, the first
  process cannot persist the late reply through a replacement connection, and provider
  cancellation is attempted. Separate tests simulate unlock failure and verify that the
  connection is invalidated and not reused by the pool.
- A minimum-pool test runs a full turn with `pool_size=1` and `max_overflow=0`, confirming
  that the lock and both short write transactions use the same physical connection and
  do not require a second pool checkout. Cancellation, timeout, and all completion paths
  verify release or invalidation before resources are returned.

Use the fake provider in the normal test suite. Manual Ollama/OpenRouter checks are
optional and must not be prerequisites for CI or local automated validation.

## Implementation Validation Status

- Validation completed on 2026-12-22 in a disposable Python 3.12 Docker container.
  `whatsapp_ai_test` was the explicit target for Alembic, seed, and pytest; the separate
  Compose API startup used `whatsapp_ai`.
- `alembic upgrade head` applied migration `0001_initial`, and `alembic current`
  reported `0001_initial (head)` against `whatsapp_ai_test`. The seed command completed
  twice. Separately, `docker compose up -d --build api` started the API; its startup
  logs showed the migration and seed command, and Docker reported the API healthy with
  `/health` returning HTTP 200.
- The full automated suite passed: **30 passed, 1 warning in 29.32s** (`pytest 8.4.2`,
  Python 3.12.16). The warning is a Starlette deprecation notice about its current
  `httpx` TestClient integration; it did not fail any test.
- The first run exposed test harness defects: E2E files could not share a module-local
  fixture; a scalar query was incorrectly treated as ORM rows; the multi-process test
  expected an extra `detail` JSON wrapper contrary to the OpenAPI response shape; and
  the unlock test inspected SQLAlchemy's `invalidated` property after the connection was
  closed. These checks were corrected without weakening the scenarios or changing
  production behavior. The suite was rerun in full and passed.
- `TEST_DATABASE_URL` defaults to the dedicated `whatsapp_ai_test` database, and
  fixtures reject names not ending in `_test`. A direct guard check accepted the test
  default and rejected `whatsapp_ai`.
- T010, T023, T030, T037, and T039 are complete based on the migration, Compose health,
  seed, and full-suite results above.

## Individual Guided Evaluation Protocol

One evaluator runs these five scenarios against the fake provider from a clean local
database. A scenario passes only when every expected observation is true. The five-case
evaluation passes only when all five scenarios pass. Record the date, app revision,
environment, and observed pass/fail after actually running each case; leave it as
**Not run** before execution.

**Evaluation date**: 2026-12-22

**App revision**: Working tree; the repository has no Git `HEAD` commit (`git rev-parse --verify HEAD` returned no revision).

**Environment**: Docker Compose; PostgreSQL 16; Python 3.12.16; pytest 8.4.2; Playwright Chromium; fake provider; dedicated `whatsapp_ai_test` database.

| Case | Steps | Objective pass criteria | Result |
|---|---|---|---|
| E1: First turn | Select demo identity A, start a conversation, send a valid message. | UI shows the exact user text and a non-empty fake reply, both in the selected conversation and in order. | Pass — browser E2E `test_select_identity_start_send_and_see_fake_reply`. |
| E2: Same-conversation context | Send a follow-up in the conversation from E1. | The fake-provider test record contains the earlier turns from that conversation in order. | Pass — `RecordingFake` evaluation captured the earlier user and assistant turns in order. |
| E3: Conversation isolation | Start a second conversation and send a message that differs from E1. | The second fake-provider request contains no messages from the first conversation. | Pass — `RecordingFake` evaluation showed the second conversation call contained only its own user message. |
| E4: Identity isolation | Switch to demo identity B and try to open A's conversation by its ID; also call a protected endpoint with a missing and an unknown identity header. | The foreign conversation returns `404`; the missing/unknown identity returns `401`; no protected content appears. | Pass — browser E2E identity-switch test and API checks for foreign `404`, missing `401`, and unknown `401`. |
| E5: Failure and recovery | Trigger fake provider error and timeout, then send again after each completed failure. | Each failure keeps the accepted user message, adds no assistant reply, shows a safe failure message, and releases the lock so a later turn can proceed. | Pass — browser E2E verified safe error/timeout display and no fabricated reply; API evaluation verified user-only history after each failure and a successful follow-up in the same conversation after both error and timeout. |

Do not replace **Not run** with a pass/fail result until the scenario has been executed.

## Known Limitations

- Demo identities are not authentication and do not protect a publicly exposed app.
- One active send per conversation is enforced across app processes sharing PostgreSQL;
  no production throughput or availability target is defined.
- Each active turn reserves one connection per API process for up to 30 seconds. Pool
  capacity therefore bounds parallel work; pool settings must be budgeted across all
  processes. A single-connection pool supports one active turn because lock ownership
  and persistence share that connection.
- The lock coordinates processes only while they share the same PostgreSQL database.
  Loss of the lock connection releases it; the app attempts to cancel provider work and
  discards late replies. It does not reconnect or use another connection to persist the
  result, although cancellation inside an external provider is not guaranteed.
- Retention/deletion, rate limiting, production deployment, and WhatsApp integration
  are not covered by this increment.
