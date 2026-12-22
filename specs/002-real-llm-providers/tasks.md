---
description: "Implementation tasks for real Ollama and OpenRouter providers"
---

# Tasks: Uso de provedores reais de IA

**Input**: Design documents from `specs/002-real-llm-providers/`

**Prerequisites**: `plan.md`, `spec.md`, `research.md`, `data-model.md`,
`contracts/provider-http.md`, and `quickstart.md`.

**Tests**: Required by the specification. Provider contract and API tests use
deterministic responses and must run without external provider access. The real smoke
tests are separate acceptance tasks.

**Organization**: Tasks are grouped by the three P1 user stories. Existing adapters
and feature 001 guarantees are the baseline; do not create duplicate modules or alter
the PostgreSQL turn-lock design.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: Can run in parallel because it uses separate files and has no incomplete dependency.
- **[Story]**: User story label from `spec.md`.
- Every task names the file(s) to create, change, or use for validation.

## Phase 1: Setup

**Purpose**: The backend, dependencies, provider port, and provider settings already
exist. No project initialization or new runtime dependency is required.

## Phase 2: Foundational (Blocking Prerequisites)

**Purpose**: Provide deterministic HTTP-response controls shared by both provider
contract test modules; no test may call an external endpoint.

- [x] T001 [P] Add deterministic provider-configuration tests for the default fake and explicit Ollama/OpenRouter adapter selection in `backend/tests/unit/test_provider_configuration.py`, plus reusable monkeypatch-based HTTP response, request-capture, and timeout/error helpers in `backend/tests/unit/conftest.py`.

**Checkpoint**: The shared test harness can return scripted JSON/status responses and
transport exceptions without network access.

## Phase 3: User Story 1 - Conversar usando Ollama (Priority: P1)

**Goal**: A configured Ollama model receives ordered conversation context and returns
validated assistant text; failures keep the accepted user message and do not add a
fabricated assistant reply.

**Independent Test**: Provider contract tests use scripted HTTP responses without
Ollama. The independent real smoke acceptance uses a reachable Ollama service and
available model through the application, then verifies the reply persisted in the
selected conversation.

### Tests for User Story 1

- [x] T002 [P] [US1] Add deterministic Ollama contract tests for URL, model, ordered messages, `stream: false`, completed assistant response parsing, malformed/empty response, HTTP failure, and timeout in `backend/tests/unit/test_ollama_provider.py`.

### Implementation for User Story 1

- [x] T003 [US1] Harden the Ollama adapter to satisfy the contract tests and map provider failures safely in `backend/app/infrastructure/llm/ollama.py`, mapping `ChatMessage.role` and `ChatMessage.content` and using `ProviderConfiguration.ollama_base_url`, `ProviderConfiguration.ollama_model`, and `ProviderConfiguration.llm_timeout_seconds` as defined in `data-model.md`.
- [x] T004 [US1] Run the real Ollama smoke procedure through the application, verify a non-empty answer persists in the selected conversation and history remains isolated, then record the actual date, non-sensitive setup, and observed outcome in `specs/002-real-llm-providers/quickstart.md`; if Ollama is unavailable, record the attempt as pending without blocking deterministic tests. Passed on 2026-12-22 through the UI after local model warm-up; non-empty assistant reply persisted, reloaded in order, and remained isolated from the other demo identity.

**Checkpoint**: Ollama's deterministic contract passes; the real smoke result is
recorded as pass or pending with evidence and no secrets.

## Phase 4: User Story 2 - Conversar usando OpenRouter (Priority: P1)

**Goal**: A configured OpenRouter model receives authorized ordered context and returns
validated assistant text; absent/rejected credentials and provider failures are safe,
and accepted user messages remain in history.

**Independent Test**: Contract and missing-key API tests use scripted responses and no
credentials/network. The independent real smoke acceptance uses OpenRouter through the
application and verifies a reply persisted in the selected conversation.

### Tests for User Story 2

- [x] T005 [P] [US2] Add deterministic OpenRouter contract tests for URL, bearer header, model, ordered messages, non-streaming response parsing, absent/empty content, malformed JSON, HTTP status failures, and timeout in `backend/tests/unit/test_openrouter_provider.py`.
- [x] T006 [P] [US2] Add API regression coverage in `backend/tests/api/test_missing_openrouter_key.py` proving a missing OpenRouter key allows application startup and returns a safe turn failure, and a rejected key represented by the fictitious sentinel `sk-test-sentinel-not-a-real-secret` retains the accepted user message, adds no assistant reply, and exposes neither that sentinel nor a simulated provider error body in the API response or captured logs.

### Implementation for User Story 2

- [x] T007 [US2] Harden OpenRouter response/error handling and change provider construction so an absent key fails safely when a turn is attempted, not during app startup, in `backend/app/infrastructure/llm/openrouter.py` and `backend/app/infrastructure/llm/__init__.py`, preserving selection through `ProviderConfiguration.llm_provider`, mapping `ChatMessage.role` and `ChatMessage.content`, and using `ProviderConfiguration.openrouter_base_url`, `ProviderConfiguration.openrouter_model`, `ProviderConfiguration.openrouter_api_key`, and `ProviderConfiguration.llm_timeout_seconds` as defined in `data-model.md`.
- [x] T008 [US2] Run the real OpenRouter smoke procedure through the application, verify a non-empty answer persists in the selected conversation and the credential is absent from UI/API/diagnostics, then record the actual date, non-sensitive setup, and observed outcome in `specs/002-real-llm-providers/quickstart.md`; if OpenRouter is unavailable, record the attempt as pending without blocking deterministic tests. Passed on 2026-12-22 with one authorized UI turn; response, persistence, reload, identity isolation, and credential non-disclosure were verified.

**Checkpoint**: OpenRouter deterministic tests pass without a key/network; the real
smoke result is recorded as pass or pending and no secret is written to documentation.

## Phase 5: User Story 3 - Manter o comportamento confiável do chat (Priority: P1)

**Goal**: Provider integration preserves ordered history, user/conversation isolation,
same-conversation conflict behavior, late-result rejection, and recovery already
implemented in feature 001.

**Independent Test**: A provider-spy API test checks that only the selected conversation
history is forwarded. Existing ownership, concurrency, failure, session-loss, and
browser tests continue to pass with deterministic providers.

### Tests for User Story 3

- [x] T009 [P] [US3] Add an API regression test that sends turns in two conversations/users through a recording provider and asserts ordered context contains only the owned selected conversation in `backend/tests/api/test_provider_context_isolation.py`.
- [x] T010 [US3] Run the feature 001 regression suites for ownership/history, same-conversation `409`, cross-process lock, provider failure/timeout, late reply after session loss, and browser fake-provider flow in `backend/tests/api/test_conversation_api.py`, `backend/tests/api/test_conversation_concurrency.py`, `backend/tests/api/test_provider_failures.py`, `backend/tests/integration/test_conversation_ownership.py`, `backend/tests/integration/test_conversation_lock.py`, `backend/tests/e2e/test_chat_flow.py`, and `backend/tests/e2e/test_multi_process_concurrency.py`; record observed results in `specs/002-real-llm-providers/quickstart.md`.

**Checkpoint**: The provider integration forwards no cross-conversation context and all
feature 001 reliability regressions pass without changing the lock/session design.

## Phase 6: Polish & Cross-Cutting Acceptance

**Purpose**: Confirm full offline reproducibility, close observability/security gaps,
and enforce the explicit feature acceptance gate.

- [x] T011 Run the complete deterministic suite from `specs/002-real-llm-providers/quickstart.md` with `LLM_PROVIDER=fake` and a dedicated `*_test` database, then record the actual command, date, and result in that file; verify the run needs no internet, provider credentials, local model, or usage cost.
- [x] T012 Review `specs/002-real-llm-providers/quickstart.md` and `specs/002-real-llm-providers/contracts/provider-http.md` against the actual provider test results; keep unrun/unavailable smoke tests marked pending and declare full acceptance only after T011 and both T004/T008 real smoke tests pass. T011, T004, and T008 passed with evidence recorded; all mandatory deterministic and live smoke criteria are satisfied.

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: Existing project setup is sufficient; no code task is needed.
- **Foundational (Phase 2)**: T001 establishes shared deterministic HTTP controls and blocks provider contract tests.
- **User Stories (Phase 3+)**: US1 and US2 depend on T001 and can proceed independently. US3's cross-provider regression depends on US1 and US2 adapter work.
- **Polish (Phase 6)**: T011 follows deterministic implementation and regression work. T012 follows T011 and both live smoke tasks.

### User Story Dependencies

- **US1 (P1)**: Depends on T001; Ollama can be implemented and deterministically tested without US2.
- **US2 (P1)**: Depends on T001; OpenRouter can be implemented and deterministically tested without US1.
- **US3 (P1)**: Depends on the provider work in US1 and US2 for cross-provider regression; its tests continue using deterministic provider doubles.

### Parallel Opportunities

- T002 and T005/T006 can be developed in parallel after T001 because they use distinct test files.
- T003 and T007 can be implemented in parallel after their respective tests pass; they change separate provider modules (T007 also changes the shared factory, so it must not overlap another factory edit).
- T004 and T008 must not update `quickstart.md` concurrently; run and record them sequentially.
- T009 can be prepared independently, but its final regression run belongs after both adapters are integrated.

## Parallel Examples

```text
After T001:
- T002: Ollama deterministic contract tests
- T005: OpenRouter deterministic contract tests
- T006: Missing-key API regression

After their tests are written and failing:
- T003: Ollama adapter implementation
- T007: OpenRouter adapter and factory implementation
```

## Implementation Strategy

1. Complete the deterministic test harness.
2. Deliver Ollama as the first local-provider increment and run its offline contract tests.
3. Deliver OpenRouter independently and run its contract plus missing-key API tests.
4. Verify shared history, ownership, concurrency, timeout, and session-loss invariants.
5. Run the full deterministic suite, then run the two real smoke tests separately when their services are available.
6. Keep unavailable smoke checks pending. The feature is not fully accepted until the deterministic suite and both live smoke tests pass and are recorded.

## Notes

- Task statuses below reflect implementation and validation recorded in `quickstart.md`.
- Tests must be written before the corresponding implementation and must not be weakened to accommodate failures.
- Do not alter conversation schema, turn-lock strategy, or public conversation API unless a spec-approved change is made.
- OpenRouter smoke testing may incur usage charges; credentials must never be included in task output or `quickstart.md`.

## Phase 7: Convergence

- [x] T013 Add a CRITICAL safe provider-call latency metric, recording elapsed milliseconds, provider, and outcome for successful and failed calls without logging message content or credentials; add deterministic tests for the measurement per Constitution VII and the plan's observability decision.
