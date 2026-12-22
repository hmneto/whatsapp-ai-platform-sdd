# Research: Chat inteligente com histórico de conversas

## Decisions

### Modular monolith and API boundary

- **Decision**: One FastAPI application with domain, application, infrastructure, API,
  and static web interface boundaries.
- **Rationale**: This feature has one request/response workflow and a local simulator.
  A single deployable process meets the scope while keeping business rules independent
  of HTTP, WhatsApp, and provider implementations.
- **Alternatives considered**: Separate frontend/backend services, a SPA framework, and
  an agent framework. They introduce build/deployment or orchestration complexity not
  required by the current specification.

### Provider-neutral LLM interface

- **Decision**: A small Python provider protocol accepts ordered role/text messages and
  a deadline and returns reply text. Ollama and OpenRouter adapters translate this
  contract to their chat APIs; a fake returns deterministic replies and can simulate
  timeout and provider failure.
- **Rationale**: Both selected providers accept chat-message histories, so the domain
  can pass context without importing provider SDK types. Separate adapters avoid
  treating provider compatibility as a permanent guarantee. The model receives no
  tools or authority to perform operations.
- **Alternatives considered**: An orchestration framework, a gateway SDK, and using one
  provider's client shape as the application contract. None is needed for plain text
  generation and each increases coupling.
- **Failure rule**: Apply the 30-second deadline to the complete provider request.
  Map connection errors, provider errors, timeouts, empty replies, and unusable replies
  to an application-level failure. Do not automatically retry in this increment.

### Persistence and ownership

- **Decision**: PostgreSQL is the source of truth. Store demo identities, conversations,
  and ordered messages. Every conversation query includes both the requested
  conversation/list scope and active demo-user ownership.
- **Rationale**: Persistent storage is required for reopening the simulator and
  continuing history. PostgreSQL-backed tests validate the database and migration
  behavior used by the app.
- **Alternatives considered**: SQLite for all tests and in-memory history. SQLite can
  miss PostgreSQL-specific behavior; in-memory history cannot meet persistence across
  interface restarts. Unit tests can still use fakes where a database is unnecessary.
- **Failure rule**: Commit the accepted user message before calling the provider. A
  failed provider call leaves that user message and prior history intact; no assistant
  message is written unless a usable answer is returned.

### Cross-process turn coordination

- **Decision**: Use PostgreSQL session-level advisory locks, acquired with a nonblocking
  `pg_try_advisory_lock` call using a fixed application namespace and a unique,
  database-generated per-conversation integer key backed by a sequence/identity and a
  uniqueness constraint. Use one dedicated checked-out SQLAlchemy `Connection` for the
  duration of the turn and for all message writes.
- **Rationale**: PostgreSQL owns the lock state, so independent application processes
  connected to the same database coordinate on the same key. A session-level lock can
  stay held while the LLM request runs without keeping a write transaction open. A
  second request for that key gets `409 Conflict` before writing a message; another
  conversation uses a different key and can proceed.
- **Ownership and release rule**: Commit the acquisition statement immediately. Persist
  the user message and assistant reply in separate short transactions on the same
  physical connection that owns the session lock; hold no transaction open during the
  provider request. This ties the ability to persist to the lock-owning PostgreSQL
  session. If that session is lost, fail the turn, do not reconnect or switch connections
  for persistence, and discard any late provider result. Attempt provider cancellation,
  while recognizing upstream cancellation may not be immediate. In `finally`, return
  the connection to the pool only after `pg_advisory_unlock` returns `true`; if the
  result is false or unavailable, invalidate the connection so its physical session is
  discarded. Pool rollback/reset alone is not treated as lock release.
- Complete and release any preliminary identity/ownership query before checking out the
  turn connection. Repository writes use the supplied connection and do not open a
  second session while a turn is active.
- **Pool rule**: Configure SQLAlchemy `pool_size`, `max_overflow`, and `pool_timeout`
  per API process.
  Each active LLM turn holds one pool connection and reuses it for both short writes, so
  a pool of one connection with no overflow supports one active turn. More simultaneous
  turns require more per-process capacity, and the sum across processes must fit the
  PostgreSQL connection budget. No production throughput target or fixed larger pool
  size is introduced.
- **Alternatives considered**: A process-local mutex fails across application
  processes. Holding a row lock/write transaction across the model call ties up database
  resources for up to 30 seconds. A persisted boolean lock needs stale-lock recovery
  and lease-expiration rules. The advisory lock avoids both tradeoffs for this local
  increment.
- **Limitations**: Every process must use the same PostgreSQL database, namespace, and
  mapping. Each in-flight model call holds one pool connection for up to 30 seconds, so
  the pool bounds cross-conversation parallelism. PostgreSQL lock capacity and aggregate
  connection budget remain operational limits; no production load target is claimed.
  If the lock session is lost during an upstream call, the provider may continue briefly
  if cancellation is delayed, but the lost connection cannot commit and no replacement
  connection may persist its late result.

### Test boundaries

- **Decision**: Pytest unit tests cover domain/application rules; PostgreSQL-backed
  integration tests cover repositories, migrations, and independent PostgreSQL lock
  sessions, forced session loss, late provider results, unlock failure, connection-pool
  invalidation, and the one-connection minimum pool; FastAPI TestClient covers API
  contracts; pytest with Playwright covers the browser conversation flow, including a
  two-process concurrency check.
- **Rationale**: API tests alone do not verify the requested browser simulator. The
  deterministic fake keeps the automated suite independent of network availability,
  local model hardware, and paid API credentials.
- **Alternatives considered**: Live provider calls in the normal suite and API-only
  E2E. Live calls are nondeterministic and can cost money; API-only E2E misses UI
  behavior. Ollama and OpenRouter remain optional manual smoke-test targets.
- **Guided evaluation**: One evaluator runs five fixed scenarios against the fake
  provider. Each has a binary, observable pass condition recorded in the quickstart;
  results remain marked not run until execution.

## Operational and Security Notes

- The demo identity is a selected ownership context, not proof of real-world identity.
  This feature does not provide authentication or account security.
- Protected API routes return `401` when the demo identity header is missing or unknown;
  the identity-list route is intentionally available before identity selection. This
  header is still not real authentication.
- `OPENROUTER_API_KEY` and provider configuration are server-side environment values;
  they must not be served to browser code, logged, or committed.
- Logs may include operation, request, conversation, provider name, duration, and
  failure category. They must not include message text, provider secrets, or complete
  model prompts.
- The local Compose configuration runs the API and PostgreSQL. Ollama can be configured
  as a separately running local provider; OpenRouter is optional and requires a key.
- No deployment, throughput, availability, or data-retention target is inferred from
  this first local increment.

## References

- [FastAPI request bodies and Pydantic validation](https://fastapi.tiangolo.com/tutorial/body/)
- [FastAPI dependency overrides for tests](https://fastapi.tiangolo.com/advanced/testing-dependencies/)
- [SQLAlchemy session and transaction basics](https://docs.sqlalchemy.org/en/20/orm/session_basics.html)
- [Alembic autogenerate](https://alembic.sqlalchemy.org/en/latest/autogenerate.html)
- [Pytest fixtures](https://docs.pytest.org/en/stable/reference/fixtures.html)
- [Playwright pytest plugin](https://playwright.dev/python/docs/test-runners)
- [Ollama chat API](https://github.com/ollama/ollama/blob/main/docs/api.md)
- [OpenRouter quickstart](https://openrouter.ai/docs/quickstart)
- [Ollama authentication](https://docs.ollama.com/api/authentication)
- [OpenRouter API key usage](https://learn.openrouter.ai/courses/first-request/make-a-request)
- [PostgreSQL advisory locks and session cleanup](https://www.postgresql.org/docs/current/explicit-locking.html#ADVISORY-LOCKS)
