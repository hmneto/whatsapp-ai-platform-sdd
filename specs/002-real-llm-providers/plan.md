# Implementation Plan: Uso de provedores reais de IA

**Branch**: `002-real-llm-providers` | **Date**: 2026-12-22 | **Spec**: [spec.md](./spec.md)

## Summary

Complete and verify the existing provider-neutral chat integration with Ollama and
OpenRouter. Preserve the fake provider as the default and as the deterministic test
double. Harden the existing `httpx` adapters for response validation, safe failure
mapping, server-side configuration, and the 30-second request deadline. Keep provider
calls behind the application port and preserve the current PostgreSQL session-lock and
same-connection persistence behavior. Acceptance requires an offline deterministic
automated suite plus separately run, observed live smoke tests for both providers.

## Technical Context

**Language/Version**: Python 3.12 (project requires Python >=3.12)

**Primary Dependencies**: Existing FastAPI, Pydantic Settings, SQLAlchemy 2, Psycopg,
Pytest, and `httpx`; no new runtime dependency planned.

**Storage**: Existing PostgreSQL conversation and message schema; no provider-specific
tables or migration are required.

**Testing**: Pytest unit/API tests with `httpx.MockTransport` or an equivalent in-process
transport for provider contracts; existing PostgreSQL integration and browser E2E tests
for chat behavior; separate manual live smoke procedures for Ollama and OpenRouter.

**Target Platform**: Existing Linux container/local development deployment; provider
endpoints are configured on the server.

**Project Type**: Existing modular monolith with FastAPI API and static browser chat.

**Performance Goals**: Preserve the existing 30-second provider deadline and safe
timeout response. No throughput or provider latency target beyond that deadline is
introduced.

**Constraints**: The standard automated suite must run without internet, provider
credentials, a local model, or usage costs. Live smoke tests are separate and required
for full feature acceptance. Secrets stay server-side. No automatic provider retries,
streaming, tools, orchestration, or provider choice per user/conversation.

**Scale/Scope**: One configured provider per application process; Ollama and OpenRouter
are supported alongside the existing fake. Existing multi-process conversation
concurrency is coordinated through shared PostgreSQL and is unchanged.

## Constitution Check

*Gate: reviewed before Phase 0 research and again after Phase 1 design.*

| Principle | Gate result | Plan evidence |
|---|---|---|
| I. Spec-Driven Development | Pass | Work is limited to the clarified provider feature; adapter behavior, failures, and live acceptance are specified. |
| II. Incremental Development | Pass | Reuse existing `httpx` adapters and fake; avoid new providers, libraries, retries, and operational services. |
| III. Modular Architecture | Pass | Keep the application port provider-neutral and vendor-specific HTTP details in infrastructure adapters. |
| IV. AI Engineering | Pass | Validate response shape and non-empty text deterministically; provider output cannot invoke operations. |
| V. Quality and Testing | Pass | Deterministic offline provider contract tests and regressions plus separately recorded live smoke tests. |
| VI. Security and Reliability | Pass | Keep key server-side, redact errors, preserve turn ownership, user history, timeout, and connection-lock cleanup. |
| VII. Observability | Pass | Map provider status and failures to safe categories without logging prompt, response, or authorization header. |
| VIII. Verifiable Learning | Pass | Research, data model, contracts, and quickstart describe decisions, alternatives, limitations, and repeatable validation. |

No constitution violations require an exception.

## Existing Structure and Scope

The implementation already contains the following baseline components:

- `backend/app/application/ports.py`: provider-neutral synchronous `LLMProvider` port.
- `backend/app/domain/providers.py`: chat message and provider failure types.
- `backend/app/infrastructure/llm/fake.py`: deterministic fake provider.
- `backend/app/infrastructure/llm/ollama.py` and `openrouter.py`: direct HTTP adapters.
- `backend/app/infrastructure/llm/__init__.py`: configured provider factory.
- `backend/app/config.py` and `.env.example`: provider, URL, model, credential, and timeout settings.
- `backend/app/application/conversations.py`: provider invocation within the existing protected turn.

Plan changes as completion/hardening of this baseline, not as duplicate provider
implementations. The existing API's conversation routes and OpenAPI surface do not
need a new endpoint or schema for this feature.

## Architecture and Decisions

1. **Retain the provider port and direct `httpx` adapters.** Continue passing the
   conversation's ordered role/content messages and the existing timeout through the
   port. Keep Ollama and OpenRouter request formatting and response parsing in their
   respective infrastructure adapters. Do not add an OpenAI SDK or orchestration layer.
2. **Use non-streaming requests.** Ollama requests set `stream: false`; OpenRouter uses
   its non-streaming chat-completions request. This matches the current synchronous
   string-returning port and lets the application validate the complete response before
   persistence.
3. **Validate provider responses.** Require the expected response envelope, assistant
   text content, and non-empty normalized text. Reject absent, malformed, null, or empty
   content through the existing safe provider failure path; never persist raw provider
   payloads or partial output.
4. **Preserve safe status mapping and no retries.** Translate timeout separately from
   connection, HTTP, and response-shape failures. Do not include provider response
   bodies, credentials, prompts, or authorization headers in client errors or logs. Do
   not retry 401/402/404/429/5xx responses automatically in this increment.
5. **Handle missing OpenRouter credentials during a turn.** Application creation must
   not crash solely because `OPENROUTER_API_KEY` is empty. The selected adapter should
   return a safe provider failure when invoked without a key, allowing the conversation
   service to retain the accepted user message and return the specified failure. A
   rejected key follows the same safe path. The key remains exclusively in server
   configuration and the outbound Authorization header.
6. **Keep provider selection server-side and singular.** Preserve `LLM_PROVIDER` and
   existing server configuration variables. Fake remains the default. Do not expose
   provider selection or credential entry in the browser and do not persist provider
   credentials in PostgreSQL.
7. **Preserve chat turn invariants.** Use the existing single connection for the
   PostgreSQL session advisory lock and short user/assistant transactions. No provider
   change may introduce a replacement connection, alter 409 behavior, weaken ownership
   checks, or persist a late assistant answer after session loss or timeout.
8. **Separate automated and live validation.** Automated tests use a fake or in-process
   HTTP transport and must be runnable offline. Live smoke tests exercise one real
   request through the application UI/API for each configured provider, verify the
   reply is persisted in the selected conversation, and record only non-sensitive
   evidence in `quickstart.md`. Unavailable providers remain pending; this does not
   block deterministic tests but does block full feature acceptance.

## Provider Contract Summary

- **Ollama**: `POST {OLLAMA_BASE_URL}/api/chat`, with the configured model, ordered
  messages, and `stream: false`; consume the assistant content in the completed chat
  response. Missing-model and unavailable/overloaded responses are safe provider
  failures.
- **OpenRouter**: `POST {OPENROUTER_BASE_URL}/chat/completions`, with model and ordered
  messages plus server-side `Authorization: Bearer ...`; consume the first assistant
  message's textual content. Missing/rejected key, unavailable model, quota/rate limits,
  and service errors are safe provider failures.
- **Application API**: unchanged. Existing message request, response, status, history,
  and turn ownership contracts remain defined by feature 001. Provider errors preserve
  the accepted user-message response contract and do not expose raw provider details.

Detailed outbound HTTP shapes and validation are in
[contracts/provider-http.md](./contracts/provider-http.md); the conversation data
model remains described in [data-model.md](./data-model.md).

## Testing Strategy

- **Unit/provider contract**: verify each adapter's URL, method, JSON body, ordered
  messages, non-stream setting where supported, Authorization header behavior, valid
  parsing, empty/malformed response rejection, HTTP failures, and timeout mapping using
  an in-process transport. Assert secrets and provider response bodies are absent from
  user-safe errors and captured logs.
- **Configuration**: verify fake is the default; each real provider is selected from
  server settings; missing OpenRouter key does not prevent application startup but
  produces a safe failed turn with user message retained; unknown provider selection
  fails configuration safely.
- **Application/API regression**: verify success persists user and assistant messages;
  provider failure/timeout persists only the accepted user message; ownership and
  ordered context remain scoped to one conversation and identity.
- **Concurrency regression**: retain same-conversation `409`, different-conversation
  progress, lock release on completion/failure/timeout, lost-session late-reply discard,
  and invalidated-connection behavior using the existing PostgreSQL tests. Add a
  provider-boundary regression only where needed to show real adapters do not change
  these invariants.
- **E2E deterministic**: run the browser chat against the fake to confirm selection,
  send, displayed reply, and persisted history without any provider service.
- **Live acceptance**: separately run one real Ollama and one real OpenRouter smoke
  test, each with available service/model/configuration, then record date, non-sensitive
  configuration, evidence, and result in `quickstart.md`. No fake response counts as a
  live smoke pass.

## Alternatives Considered

| Decision | Chosen | Alternative | Reason |
|---|---|---|---|
| Provider HTTP client | Existing direct `httpx` | Add OpenAI SDK or provider SDKs | Current HTTP dependency and small request/response surface suffice; extra packages add no needed behavior. |
| Automated provider validation | In-process transport and fake | Live calls in normal pytest | Offline, deterministic execution avoids network, secrets, model setup, and cost. |
| Live provider validation | Separate real smoke tests for both providers | Optional smoke or mock-only acceptance | Explicit user decision requires proof of actual communication for full acceptance. |
| Provider errors | Safe normalized failure categories, no retries | Return raw provider errors or retry automatically | Raw errors risk leaking data; retries add latency/cost and complicate turn semantics. |
| Persistence | Existing PostgreSQL schema and turn path | Store provider configuration or raw exchanges separately | No new durable entity is needed; conversation history already stores accepted text. |

## Learning Record and Known Limits

- **Concepts**: replaceable HTTP adapters; non-streaming chat contracts; response
  validation; timeout and safe failure mapping; secret handling; deterministic transport
  tests versus live integration smoke tests; preservation of transaction and lock
  boundaries around external calls.
- **Rationale and alternatives**: recorded in this plan and
  [research.md](./research.md).
- **Known limits**: provider models and availability vary; real smoke results are tied
  to the recorded date/model/configuration and do not establish future availability or
  answer quality. OpenRouter smoke may incur usage charges. Ollama smoke requires a
  separately available local service and downloaded model. No automated retry, token
  streaming, provider-specific model discovery, cost accounting, or quality benchmark
  is introduced. The deterministic suite and both real smoke tests were recorded as
  passed on 2026-12-22 in `quickstart.md`; those results do not establish future provider
  availability or answer quality.

## Constitution Check (Post-Design)

All gates remain **Pass** after design. The design reuses the existing modular
application, protects secrets and per-conversation isolation, retains deterministic
automated tests, and adds live checks only as separately recorded acceptance evidence.
No extra technology or project boundary was introduced.

## Project Structure

### Documentation (this feature)

```text
specs/002-real-llm-providers/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── provider-http.md
└── spec.md
```

### Source Code (existing project)

```text
backend/
├── app/
│   ├── application/
│   │   ├── conversations.py
│   │   └── ports.py
│   ├── config.py
│   ├── domain/
│   │   └── providers.py
│   ├── infrastructure/
│   │   └── llm/
│   │       ├── fake.py
│   │       ├── ollama.py
│   │       └── openrouter.py
│   └── interfaces/
│       └── api/
├── tests/
│   ├── unit/
│   ├── api/
│   ├── integration/
│   └── e2e/
└── pyproject.toml
```

**Structure Decision**: Keep feature work in the current backend and provider adapter
modules. Add provider contract tests under `backend/tests/unit/` and, if required by
existing test setup, application wiring/API regressions under `backend/tests/api/`.
The application OpenAPI document does not change because this feature adds no public
route or payload shape.

## Complexity Tracking

No constitution violations or additional project boundaries require justification.
