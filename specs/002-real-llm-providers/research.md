# Research: real LLM providers

## Decision: keep the current provider port and `httpx` adapters

**Rationale**: The project already depends on `httpx`, defines a synchronous
provider-neutral `LLMProvider.generate(messages, timeout)` port, and has thin adapters
for both services. Their request shapes are small and map directly to the chat use case.
Direct HTTP keeps infrastructure code explicit and introduces no dependency.

**Alternatives considered**: OpenAI SDK or separate provider SDKs. They offer additional
features that this increment does not use and would add dependencies or provider-specific
abstractions without improving the simple text-only call.

## Decision: use non-streaming chat requests and validate the full response

**Rationale**: The application port returns one string synchronously and persists only
after the call succeeds. A complete JSON response can be checked for the expected
envelope and non-empty assistant text before it reaches the conversation service.
Ollama's chat endpoint supports ordered `messages`, and its streaming behavior defaults
to enabled, so the adapter must request `stream: false`.

**Alternatives considered**: Streaming tokens to the browser. Streaming would require a
different API/UI and persistence lifecycle and is outside the current feature.

## Decision: normalize provider failures and do not automatically retry

**Rationale**: The current domain already represents provider unavailability, timeout,
invalid replies, and lost turn sessions. Map transport, HTTP status, missing model/key,
quota/rate-limit, and invalid response failures into safe categories. Keep the accepted
user message and existing lock cleanup semantics. Avoid logging prompts, replies,
provider error bodies, or authorization values. Do not retry requests in this increment:
retrying can increase latency and OpenRouter usage and complicate the one-turn lifecycle.

**Alternatives considered**: Forward raw provider error payloads or retry transient
failures. Raw payloads can expose sensitive details; automatic retries require a retry
budget/idempotency policy not present in the spec.

## Decision: missing OpenRouter key is a turn failure, not an app startup failure

**Rationale**: The specification requires the user to receive a safe failure after a
valid message is accepted, with the user message retained and no assistant reply. The
existing provider factory raises during application creation if the key is empty, which
prevents that behavior. Keep app construction available and make an empty key fail
through the normal provider error path when a turn is attempted.

**Alternatives considered**: Fail application startup or add a configuration endpoint.
Startup failure contradicts the specified turn behavior; a configuration endpoint is
outside scope and would expose unnecessary surface.

## Decision: split offline automated tests from required real smoke tests

**Rationale**: Unit and application tests use deterministic fake results and an
in-process HTTP transport, so they need no internet, credentials, model installation,
or paid calls. A separate smoke procedure for each real provider proves live
communication through the application. Record only observed, non-sensitive evidence in
`quickstart.md`; an unavailable provider remains pending and is not represented as a
pass.

**Alternatives considered**: Live provider calls in the normal test suite, or mock-only
acceptance. Live calls make routine tests non-reproducible and potentially costly;
mock-only acceptance does not prove communication with the real services and conflicts
with the explicit acceptance decision.

## Sources

- Ollama, Chat API: <https://docs.ollama.com/api/chat>
- Ollama, API errors: <https://docs.ollama.com/api/errors>
- Ollama, FAQ (queue and availability behavior): <https://docs.ollama.com/faq>
- OpenRouter, API quickstart: <https://openrouter.ai/docs/quickstart>
- OpenRouter, making a request: <https://learn.openrouter.ai/courses/first-request/make-a-request>
- OpenRouter, handling request failures: <https://learn.openrouter.ai/courses/first-request/when-a-request-fails>

The provider endpoint formats and status behavior were checked against the official
documentation on 2026-12-22. Live service behavior remains subject to provider/model
availability; this research does not count as a smoke-test result.
