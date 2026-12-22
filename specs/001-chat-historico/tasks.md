---
description: "Task list for the chat with conversation history feature"
---

# Tasks: Chat inteligente com histórico de conversas

**Input**: Design documents from `specs/001-chat-historico/`

**Prerequisites**: [plan.md](./plan.md), [spec.md](./spec.md), [research.md](./research.md), [data-model.md](./data-model.md), [contracts/](./contracts/), [quickstart.md](./quickstart.md)

**Tests**: Included because FR-012 explicitly requires reproducible automated tests, and the specification requires unit, integration, API, and end-to-end coverage.

**Organization**: Tasks are ordered by dependency and grouped by the three prioritized user stories.

## Phase 1: Setup

**Purpose**: Initialize the Python project, local services, and planned package layout.

- [x] T001 Initialize runtime and development dependencies, pytest configuration, and package metadata in `backend/pyproject.toml`.
- [x] T002 [P] Define the API and PostgreSQL services, health check, persistent local database volume, and environment wiring in `compose.yaml`, `backend/Dockerfile`, and `.env.example`.
- [x] T003 [P] Create the planned Python package and test directory scaffolding with `__init__.py` files under `backend/app/` and `backend/tests/`.

## Phase 2: Foundational

**Purpose**: Complete database, configuration, identity, provider, and operational foundations required by all stories.

- [x] T004 Load database, provider selection, model names, and server-side credentials from environment configuration in `backend/app/config.py`.
- [x] T005 Configure the SQLAlchemy engine, session lifecycle, declarative base, database dependency, and per-process `pool_size`/`max_overflow`/`pool_timeout` settings in `backend/app/infrastructure/database.py`.
- [x] T006 Configure Alembic to use the application metadata and the Compose database URL in `backend/alembic.ini` and `backend/alembic/env.py`.
- [x] T007 Implement the seeded demo identity model and idempotent seed operation in `backend/app/infrastructure/models.py` and `backend/app/infrastructure/seed.py`, following `data-model.md` definitions for `DemoUser.id`, `DemoUser.display_name`, and `DemoUser.is_active`.
- [x] T008 [P] Add request correlation and structured failure logging without logging message content, prompts, or provider secrets in `backend/app/main.py`.
- [x] T009 [P] Define repository, provider, and conversation-turn-lock protocols plus typed application-level provider failures in `backend/app/application/ports.py` and `backend/app/domain/providers.py`.
- [x] T010 Create and verify the initial Alembic migration for demo identities in `backend/alembic/versions/`, then wire the Compose API command to apply migrations and run the idempotent seed before serving in `compose.yaml`.

**Checkpoint**: Local API and PostgreSQL can start, demo identities can be seeded repeatably, and shared ports are defined.

## Phase 3: User Story 1 - Conversar com o assistente (Priority: P1) 🎯 MVP

**Goal**: Create a conversation, accept valid text, and show a contextual response from the selected provider.

**Independent Test**: With PostgreSQL and the fake provider, start a conversation, send valid text, and verify both messages are returned and persisted in that conversation; invalid text creates no message.

### Tests for User Story 1

- [x] T011 [P] [US1] Add unit tests for trimming, blank-text rejection, length rejection, and provider reply validation in `backend/tests/unit/test_conversation_rules.py`.
- [x] T012 [P] [US1] Add PostgreSQL integration tests for conversation creation, message persistence, sequence ordering, and advisory-lock behavior in `backend/tests/integration/test_conversation_repository.py` and `backend/tests/integration/test_conversation_lock.py`; cover same-conversation exclusion, different-conversation independence, short user/assistant transactions on the same physical lock connection, cancellation and timeout cleanup, forced connection loss while the fake LLM is delayed, late-reply rejection, failed unlock, connection invalidation/non-reuse, and successful completion with `pool_size=1` and `max_overflow=0`.
- [x] T013 [P] [US1] Add API contract tests for demo-user selection, create/send success, invalid text, missing/unknown identity `401`, and same-conversation `409` with unchanged history in `backend/tests/api/test_conversation_api.py` and `backend/tests/api/test_conversation_concurrency.py`.

- [x] T014 [P] [US1] Add a deterministic browser E2E test that selects a demo identity, starts a conversation, sends text, and verifies the fake-provider reply in `backend/tests/e2e/test_chat_flow.py`.
- [x] T015 [P] [US1] Add E2E tests using two independent application processes and the shared PostgreSQL database to verify same-conversation `409`, simultaneous progress for different conversations, and that after the original lock connection is terminated during a delayed fake-provider call the second process acquires the lock while the first process discards its late reply in `backend/tests/e2e/test_multi_process_concurrency.py`.

### Implementation for User Story 1

- [x] T016 [P] [US1] Define conversation and message domain values and validation in `backend/app/domain/conversations.py`, using `data-model.md` definitions for `Conversation.id`, `Conversation.created_at`, `Conversation.updated_at`, `Conversation.next_sequence`, `Message.id`, `Message.conversation_id`, `Message.sequence_number`, `Message.role`, `Message.content`, and `Message.created_at`.
- [x] T017 [P] [US1] Implement SQLAlchemy conversation and message tables plus their Alembic migration in `backend/app/infrastructure/models.py` and `backend/alembic/versions/`, giving `Conversation.turn_lock_key` a positive database identity/sequence and unique constraint, and following `data-model.md` definitions for `Conversation.id`, `Conversation.owner_id`, `Conversation.created_at`, `Conversation.updated_at`, `Conversation.next_sequence`, `Conversation.turn_lock_key`, `Message.id`, `Message.conversation_id`, `Message.sequence_number`, `Message.role`, `Message.content`, and `Message.created_at`.
- [x] T018 [US1] Implement PostgreSQL advisory-lock acquisition/release and start/send use cases in `backend/app/infrastructure/conversation_locks.py` and `backend/app/application/conversations.py`; use one checked-out physical SQLAlchemy connection for lock acquisition and both short message-write transactions, keep no transaction open during the LLM call, reject a busy conversation with `409` before writes, prohibit reconnect/replacement for the current turn, discard late replies after session loss, and return the connection to the pool only after confirmed unlock or invalidate it.
- [x] T019 [P] [US1] Implement deterministic success, controlled-delay, empty-reply, provider-error, and timeout modes behind the provider protocol in `backend/app/infrastructure/llm/fake.py`.
- [x] T020 [P] [US1] Implement server-side Ollama and OpenRouter adapters with the common provider contract and a 30-second deadline in `backend/app/infrastructure/llm/ollama.py` and `backend/app/infrastructure/llm/openrouter.py`.
- [x] T021 [US1] Define Pydantic request/response schemas and implement demo-user, create-conversation, and send-message API routes in `backend/app/interfaces/api/schemas.py` and `backend/app/interfaces/api/routes.py` according to `contracts/openapi.yaml`, including missing/unknown identity `401` and busy-turn `409` responses.
- [x] T022 [US1] Implement the initial browser chat flow for selecting an available demo identity, creating a conversation, sending text, displaying the reply, and showing a safe busy-turn message for `409` without retrying or changing local history in `backend/app/interfaces/web/static/index.html`, `backend/app/interfaces/web/static/app.js`, and `backend/app/interfaces/web/static/styles.css`.
- [x] T023 [US1] Run the tests in `backend/tests/unit/test_conversation_rules.py`, `backend/tests/integration/test_conversation_repository.py`, `backend/tests/integration/test_conversation_lock.py`, `backend/tests/api/test_conversation_api.py`, `backend/tests/api/test_conversation_concurrency.py`, `backend/tests/e2e/test_chat_flow.py`, and `backend/tests/e2e/test_multi_process_concurrency.py`; resolve failures before marking the story independently testable.

**Checkpoint**: A local user can complete the core send/receive flow using the fake provider without a paid API.

## Phase 4: User Story 2 - Retomar e consultar uma conversa (Priority: P2)

**Goal**: List, reopen, and continue persisted conversations while preventing cross-user access.

**Independent Test**: Seed two demo users with distinct histories, retrieve and continue each as its owner, then verify the other identity receives no content for a foreign conversation; reload the UI and resume an owned conversation.

### Tests for User Story 2

- [x] T024 [P] [US2] Add repository tests for owner-scoped conversation lists, message history ordering, and foreign conversation lookup in `backend/tests/integration/test_conversation_ownership.py`, citing `data-model.md` definition `Conversation.owner_id`.
- [x] T025 [P] [US2] Add API tests for owned conversation listing/history, foreign and missing conversation `404` parity, and continuation context in `backend/tests/api/test_conversation_history_api.py`.
- [x] T026 [P] [US2] Add browser E2E tests for identity switching, conversation reload/resume, and cross-user isolation in `backend/tests/e2e/test_conversation_history.py`.

### Implementation for User Story 2

- [x] T027 [US2] Implement owner-scoped list/read repository queries and continuation context loading in `backend/app/infrastructure/repositories.py` and `backend/app/application/conversations.py`, using `data-model.md` definition `Conversation.owner_id` for every ownership filter.
- [x] T028 [US2] Add owner-scoped conversation-list and message-history API routes in `backend/app/interfaces/api/routes.py` and response schemas in `backend/app/interfaces/api/schemas.py` according to `contracts/openapi.yaml`.
- [x] T029 [US2] Extend the demo identity selector to switch users and add the owned conversation list, history rendering, and reload/resume behavior in `backend/app/interfaces/web/static/index.html` and `backend/app/interfaces/web/static/app.js`.
- [x] T030 [US2] Run the tests in `backend/tests/integration/test_conversation_ownership.py`, `backend/tests/api/test_conversation_history_api.py`, and `backend/tests/e2e/test_conversation_history.py`; resolve failures before marking the story independently testable.

**Checkpoint**: Histories persist across interface restarts and are visible only to the selected owning demo identity.

## Phase 5: User Story 3 - Entender falhas e testar sem custo de IA (Priority: P3)

**Goal**: Present safe provider failure states, preserve accepted messages, and evaluate the conversation behavior with reproducible, unpaid tests.

**Independent Test**: Make the fake provider fail and time out; verify the UI/API reports failure, the user message remains persisted exactly once, prior history is unchanged, and no assistant reply is fabricated.

### Tests for User Story 3

- [x] T031 [P] [US3] Add unit tests for mapping provider connection errors, invalid/empty replies, and timeouts to application failure types in `backend/tests/unit/test_provider_failures.py`.
- [x] T032 [P] [US3] Add API tests for `503`/`504` response shapes, including `turn_session_lost`, and retained user-message IDs after fake-provider or turn-session failure in `backend/tests/api/test_provider_failures.py`.
- [x] T033 [P] [US3] Add browser E2E coverage for provider failure and timeout notices with preserved history in `backend/tests/e2e/test_provider_failures.py`.

### Implementation for User Story 3

- [x] T034 [US3] Map provider failures and the 30-second deadline to safe application/API errors while retaining the already committed user message in `backend/app/application/conversations.py` and `backend/app/interfaces/api/routes.py`.
- [x] T035 [US3] Display provider failure, timeout, and retry-later guidance without silently resending text in `backend/app/interfaces/web/static/app.js` and `backend/app/interfaces/web/static/styles.css`.
- [x] T036 [US3] Add deterministic AI evaluation cases for non-empty replies, same-conversation follow-up context, and absence of cross-user context in `backend/tests/evaluation/test_chat_evaluation.py`; document the individual five-scenario protocol and pending result fields in `specs/001-chat-historico/quickstart.md` without claiming unobserved results.
- [x] T037 [US3] Run the tests in `backend/tests/unit/test_provider_failures.py`, `backend/tests/api/test_provider_failures.py`, `backend/tests/evaluation/test_chat_evaluation.py`, and `backend/tests/e2e/test_provider_failures.py`; confirm provider cancellation and timeout leave no assistant row, release or invalidate the lock connection correctly, and allow a later turn after cleanup, then resolve failures before marking the story independently testable.

**Checkpoint**: Failure behavior is clear and safe, and the automated AI evaluation uses no paid service.

## Phase 6: Polish & Cross-Cutting Concerns

**Purpose**: Validate the complete increment and keep the documented workflow reproducible.

- [x] T038 Align the repository's `.env.example`, `compose.yaml`, migration startup, and local validation instructions with `specs/001-chat-historico/quickstart.md`.
- [x] T039 Run all unit, PostgreSQL integration, API, evaluation, and browser E2E suites and record the reproducible outcomes and known limits in `specs/001-chat-historico/quickstart.md`.

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: No dependencies; T001–T003 establish project files and local services.
- **Foundational (Phase 2)**: Depends on Setup; database, seed identities, provider ports, and logging block story work.
- **User Stories (Phases 3–5)**: Depend on the foundational phase and are delivered in priority order for the integrated UI.
- **Polish (Phase 6)**: Depends on all three stories.

### User Story Dependencies

- **US1 (P1)**: Starts after Phase 2; delivers the first independently demonstrable chat increment and MVP.
- **US2 (P2)**: Depends on US1 for the integrated chat shell; US1 has no dependency on US2 because identity listing is delivered in US1.
- **US3 (P3)**: Starts after Phase 2 for provider failure tests; integrated failure UI uses the US1 send flow. Complete after US1.

### Within Each User Story

- Write and run story tests before implementation; confirm the new tests fail for the missing behavior.
- Complete domain/schema and persistence foundations before dependent use cases and routes.
- Complete API behavior before integrating the browser flow.
- Finish the story's independent tests before moving to the next integrated story.

## Parallel Opportunities

- **Setup**: T002 and T003 can proceed alongside T001 because they edit separate files and do not depend on generated application code.
- **Foundational**: T008 and T009 can proceed in parallel after package scaffolding; both use separate files from the database setup.
- **US1 tests**: T011–T015 cover separate unit, integration, API, and E2E paths and can be drafted in parallel against the agreed contracts; T012 covers pool/session lifecycle and T015 covers cross-process recovery after session loss.
- **US1 provider adapters**: T019 and T020 are separate implementations of the provider protocol and can proceed in parallel after T009.
- **US2 tests**: T024, T025, and T026 can be drafted in parallel with seeded fixtures and the API contract.
- **US3 tests**: T031, T032, and T033 can be drafted in parallel because they cover separate layers and files.
- **Polish**: Complete T038 before T039 because the final test run also records reproducible outcomes in the quickstart guide.

## Parallel Examples

### User Story 1

```text
Task T011: unit validation and provider-result tests
Task T012: PostgreSQL persistence and sequence tests
Task T013: API contract tests
Task T014: browser US1 happy-path E2E test
Task T015: two-process PostgreSQL concurrency E2E test
```

After the provider port exists:

```text
Task T019: deterministic fake provider
Task T020: Ollama and OpenRouter adapters
```

### User Story 2

```text
Task T024: repository ownership tests
Task T025: API history and 404 tests
Task T026: browser identity-switch and resume tests
```

### User Story 3

```text
Task T031: provider failure unit tests
Task T032: provider failure API tests
Task T033: provider failure browser tests
```

## Implementation Strategy

### MVP First (User Story 1)

1. Complete Setup and Foundational phases.
2. Complete US1 create/send/reply behavior with the deterministic fake and PostgreSQL.
3. Validate US1 independently before adding history browsing and identity switching.
4. The MVP includes the minimal identity selection needed to associate a conversation, but not the full US2 ownership/history management UI.

### Incremental Delivery

1. Add US1 for a working chat flow and validate it.
2. Add US2 for persisted history, continuation, and simulated-user isolation.
3. Add US3 for explicit provider failure behavior and task-specific AI evaluation.
4. Finish with the documented full test matrix and reproducible quickstart.

### Format Validation

Every task uses the required `- [ ] Tnnn [P?] [USn?] description with file path` format. Setup, foundational, and polish tasks omit story labels; all user-story tasks include them. Data-model field constraints are referenced by canonical `Entity.field` names in their implementing tasks.

## Phase 7: Convergence

- [x] T040 [US3] Execute the five individual guided evaluation scenarios E1–E5 with the fake provider and record the actual date, revision, environment, and result for each in `specs/001-chat-historico/quickstart.md`; if a criterion fails, record the observed gap without claiming success per SC-007 (partial).
