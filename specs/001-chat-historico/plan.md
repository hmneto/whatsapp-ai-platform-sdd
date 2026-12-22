# Implementation Plan: Chat inteligente com histórico de conversas

**Branch**: `001-chat-historico` | **Date**: 2026-12-22 | **Spec**: [spec.md](./spec.md)

## Summary

Deliver a text chat that creates and resumes conversations, persists ordered
user/assistant messages in PostgreSQL, and keeps each conversation scoped to a selected
simulated user. A modular monolith will expose a FastAPI API and a small browser UI.
The application layer calls a provider-neutral language-model port implemented by
Ollama, OpenRouter, and a deterministic fake. Provider calls have a 30-second deadline;
failed calls preserve the accepted user message and never create an invented assistant
reply. PostgreSQL coordinates one active turn per conversation across app processes;
same-conversation overlap returns `409`, while different conversations can proceed in
parallel.

## Technical Context

**Language/Version**: Python 3.12 baseline

**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy 2, Alembic, Uvicorn, Psycopg

**Storage**: PostgreSQL 16 or newer, run locally with Docker Compose

**Testing**: Pytest; FastAPI TestClient; pytest-playwright for browser-level E2E

**Target Platform**: Linux containers for local development; browser for the chat UI

**Project Type**: Modular web service with a small server-served browser interface

**Performance Goals**: The UI reports provider failure by the 30-second deadline; no
throughput or latency target is defined for this local first increment.

**Constraints**: Provider credentials remain server-side; no real WhatsApp integration;
no paid model calls in automated tests; no agent orchestration framework. A selected
simulated-user identity is an authorization context for this demo, not authentication.

**Scale/Scope**: One local deployment with one or more API processes sharing PostgreSQL,
a small set of seeded demo identities, and text conversations. Production scale and
retention policy are not specified.

**Database Pool**: Configure SQLAlchemy `pool_size`, `max_overflow`, and `pool_timeout`
per application process. Each in-flight turn holds exactly one checked-out connection
for at most the provider deadline; user and assistant writes reuse that connection. A pool with
`pool_size=1` and `max_overflow=0` supports one active turn per process and is the
minimum-capacity test configuration. Higher local parallelism requires corresponding
pool capacity in each process and must fit PostgreSQL's aggregate connection limit.

## Constitution Check

*Gate: reviewed before research and again after the design artifacts.*

| Principle | Gate result | Plan evidence |
|---|---|---|
| I. Spec-Driven Development | Pass | This plan maps to the clarified specification; implementation remains gated on approval of the spec and its acceptance criteria. |
| II. Incremental Development | Pass | One useful text-chat increment; no speculative agent, retrieval, media, or channel work. |
| III. Modular Architecture | Pass | Domain/application, infrastructure, and API/web boundaries; core conversation rules have no WhatsApp or vendor dependency. |
| IV. AI Engineering | Pass | Provider output is untrusted; application validates non-empty text; providers cannot invoke tools or business operations. |
| V. Quality and Testing | Pass | Unit, PostgreSQL integration, API integration, browser E2E, multi-process concurrency, and individual guided-evaluation scenarios are planned with deterministic providers. |
| VI. Security and Reliability | Pass | Every protected conversation operation is owner-scoped server-side; secrets remain server-side; user-message persistence is separated from provider completion; PostgreSQL coordinates in-flight turns across processes. |
| VII. Observability | Pass | Structured operational events include request/conversation IDs and failure categories without message text or credentials. Cost/latency measurements can be added without a metrics service. |
| VIII. Verifiable Learning | Pass | Research, data model, contracts, and quickstart record rationale, alternatives, limits, and reproducible validation. |

No constitution violations require an exception.

## Architecture and Decisions

- Use a modular monolith in one Python application. Keep Pydantic request/response
  schemas in the API interface, domain entities and rules in the domain layer, use cases
  in the application layer, and SQLAlchemy/provider implementations in infrastructure.
- Keep the web interface intentionally small: static HTML, CSS, and browser JavaScript
  served by the FastAPI application. The browser selects a demo identity and sends it in
  `X-Demo-User-Id`; the server enforces ownership on every conversation operation.
- Store seeded demo identities as data. Do not add real account creation, passwords, or
  an authentication product in this increment.
- Define one provider port accepting ordered role/text messages and a timeout, returning
  plain reply text. Implement thin Ollama, OpenRouter, and fake adapters. Select the
  adapter through server configuration, never from a model-controlled operation.
- Persist the user message and commit it before making the provider call. Persist an
  assistant message only after receiving and validating a usable reply. A provider
  failure returns an application-level error and leaves the user message and prior
  history intact.
- Allow at most one active turn per conversation with a PostgreSQL session-level
  advisory lock. Use the database-generated unique `Conversation.turn_lock_key` and one
  fixed application namespace. Acquire non-blockingly before any message write; return
  `409 Conflict` if another turn owns the lock. Different conversation keys remain
  independently lockable.
- Use one dedicated SQLAlchemy `Connection` for the session lock and every database
  write in that turn. Acquire non-blockingly and commit the acquisition statement, then
  persist the user message and (on success) the assistant message in separate short
  transactions on that same physical PostgreSQL session. Hold no transaction open during
  the provider call. Do not reconnect, check out a replacement connection, or resume
  persistence after this connection is lost. Fail the turn and discard late provider
  results. In `finally`, return the connection to the pool only after `pg_advisory_unlock`
  confirms success; otherwise invalidate it so the physical session cannot be reused.
  PostgreSQL releases the session lock when that session ends.
- Complete any preliminary identity/ownership query and release its database resources
  before checking out the dedicated turn connection. Repository writes receive and use
  the current connection; they do not open a second session while the turn is active.
- Configure `pool_size`, `max_overflow`, and `pool_timeout` through the database
  settings per process.
  Since the lock connection also performs writes, each active turn consumes one pool
  connection rather than a lock connection plus a persistence connection. A one-connection
  pool must support one active turn; additional turns wait for capacity or receive the
  configured pool-timeout failure. Pool settings across all API processes must remain
  within the PostgreSQL connection budget.
- Apply a 30-second deadline to the complete provider call. Do not automatically retry
  a provider request in this increment. The UI must make the failure visible and avoid
  silently resending a message.
- Use PostgreSQL in integration and E2E tests so migrations, foreign keys, ownership
  queries, and persistence across interface restarts are exercised against the target
  database. Use the fake provider for all automated AI scenarios.
- Define task-specific AI evaluation checks: responses are non-empty and usable; a
  follow-up receives only its own conversation context; no response uses another demo
  user's history. The deterministic fake verifies context assembly and failure mapping;
  optional local-provider checks assess continuity on a small fixed conversation set.
- Keep only a minimal local Compose setup: API and PostgreSQL. Ollama is an optional
  separately configured local provider; OpenRouter is an optional external provider.

## API Contract Summary

The complete contract is in [contracts/openapi.yaml](./contracts/openapi.yaml).

- `GET /api/demo-users` lists the fixed demo identities available in the UI; this
  endpoint is callable before identity selection.
- `POST /api/conversations` creates an owned conversation; the active demo identity is
  supplied in `X-Demo-User-Id`.
- The demo-user endpoint is implemented with US1's foundation/API so US1 can run
  without US2. Every other endpoint requiring `X-Demo-User-Id` returns `401` when it is
  absent or unknown. This demo identity does not replace real authentication.
- `GET /api/conversations` lists only conversations owned by that identity.
- `GET /api/conversations/{conversation_id}/messages` returns only the authorized
  conversation's messages in sequence order.
- `POST /api/conversations/{conversation_id}/messages` validates and stores a text
  message, calls the selected provider, then returns both persisted messages on success.
- Invalid text returns `422`; missing, unknown, or foreign conversations return the
  same `404`; provider failure or loss of the PostgreSQL turn session after message
  acceptance returns `503`; provider deadline returns `504`. Failure
  responses state that the user message was already persisted and include its ID. A
  concurrent active turn for the same conversation returns `409` before a user message
  is written.

## Alternatives Considered

| Decision | Chosen | Alternative | Reason for choice |
|---|---|---|---|
| Application shape | One modular monolith | Separate API, worker, and web services | The feature has one synchronous flow and local scale; extra deployment boundaries add no current value. |
| Web UI | Static browser files served by FastAPI | Separate SPA framework and build pipeline | A simple simulator does not need another framework or frontend toolchain. |
| LLM integration | Small provider port with three adapters | Agent orchestration framework or general gateway | Only text generation is in scope; a small port keeps provider replacement explicit. |
| Automated LLM tests | Deterministic fake | Live Ollama/OpenRouter for routine tests | Tests remain repeatable, fast, and free of network/API-key dependence. |
| Database tests | PostgreSQL via Compose | SQLite for all tests | SQLite would not validate PostgreSQL migrations and ownership/query behavior faithfully. |
| Browser E2E | Pytest with Playwright | API-only TestClient E2E | Browser coverage verifies the required simulator UI as well as the conversation flow. |
| Turn coordination | PostgreSQL session advisory lock and same-connection short writes, scoped by a DB sequence/identity key | In-memory lock or write transaction held during model generation | PostgreSQL coordinates separate app processes; same-session writes make loss of lock ownership also remove the ability to persist a late result. Session locks avoid holding a transaction open during generation. |

## Learning Record and Limits

- **Concepts studied**: modular monolith boundaries; persistence and transaction
  boundaries around provider calls; replaceable provider contracts and deadlines;
  owner-scoped data access; unit, integration, API, and browser E2E test boundaries.
- **Technical reasons and alternatives** are recorded above and in
  [research.md](./research.md).
- **Known limits**: simulated identities are not authentication; model output can be
  incorrect; retention/deletion and rate limiting are unspecified; the local design
  does not claim production availability. Each active LLM turn reserves one PostgreSQL
  connection for up to 30 seconds, limiting parallel turns to configured per-process pool
  capacity and PostgreSQL's aggregate connection budget. Loss of the lock connection ends
  the PostgreSQL lock; the app attempts to cancel the provider call and discards late
  replies. Provider-side cancellation cannot be guaranteed, but the lost connection
  cannot be replaced to persist that turn's result.
- **Reproduction**: follow [quickstart.md](./quickstart.md) and use the fake provider
  for deterministic scenarios. Optional live-provider checks are not required to
  reproduce automated outcomes.

## Project Structure

### Documentation (this feature)

```text
specs/001-chat-historico/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── openapi.yaml
└── tasks.md                 # Created by $speckit-tasks, not by this command
```

### Source Code (repository root)

```text
backend/
├── Dockerfile
├── pyproject.toml
├── alembic.ini
├── alembic/
│   └── versions/
├── app/
│   ├── domain/
│   │   ├── conversations.py
│   │   └── providers.py          # Provider port and domain-level result/error types
│   ├── application/
│   │   ├── conversations.py      # Start/list/read/send use cases and ownership checks
│   │   └── ports.py              # Repository and provider protocols
│   ├── infrastructure/
│   │   ├── database.py
│   │   ├── conversation_locks.py
│   │   ├── models.py
│   │   ├── repositories.py
│   │   ├── seed.py
│   │   └── llm/
│   │       ├── fake.py
│   │       ├── ollama.py
│   │       └── openrouter.py
│   ├── interfaces/
│   │   ├── api/
│   │   │   ├── routes.py
│   │   │   └── schemas.py
│   │   └── web/
│   │       └── static/
│   │           ├── index.html
│   │           ├── app.js
│   │           └── styles.css
│   ├── config.py
│   └── main.py
└── tests/
    ├── unit/
    ├── integration/
    │   └── test_conversation_lock.py
    ├── api/
    ├── evaluation/
    └── e2e/
        ├── test_chat_flow.py
        ├── test_multi_process_concurrency.py
        ├── test_conversation_history.py
        └── test_provider_failures.py

compose.yaml
.env.example
```

**Structure Decision**: Keep one deployable Python application under `backend/` and
separate layers by responsibility inside it. PostgreSQL and the API are the only
required Compose services. Static browser files are served by the same application;
tests are separated by unit, database integration, API, and browser E2E scope.

## Phase 0: Research

See [research.md](./research.md). The user supplied the primary stack and provider
choices; research resolved adapter, persistence, and test-boundary details. No blocking
technical clarification remains.

## Phase 1: Design Artifacts

- [Data model](./data-model.md): simulated identities, conversations, messages, and
  ownership/order constraints.
- [API contract](./contracts/openapi.yaml): endpoints, schemas, headers, and error
  responses.
- [Quickstart](./quickstart.md): local Compose startup and reproducible validation.

## Post-Design Constitution Check

All eight principles pass after reviewing the proposed data model, contracts, and local
validation flow. The only deliberate limitation is the local MVP scope: no production
scale, real authentication, retention policy, or WhatsApp integration is claimed.

## Complexity Tracking

No constitution violations or additional architectural projects are proposed.
