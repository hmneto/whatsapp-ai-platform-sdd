# Data Model: real LLM providers

## Persistence impact

This feature does not add or change PostgreSQL tables. Provider selection and
connection parameters remain server configuration, and provider credentials are not
stored in the database. Existing `Conversation`, `Message`, and demo-user ownership
records from feature 001 remain authoritative.

## Provider configuration

The server-side `ProviderConfiguration` value is assembled from environment-backed
settings and is not persisted. Canonical fields used by implementation tasks are:

| Setting | Meaning | Validation/handling |
|---|---|---|
| `ProviderConfiguration.llm_provider` (`LLM_PROVIDER`) | One active adapter: `fake`, `ollama`, or `openrouter` | Server-side choice; `fake` remains the default. Unknown values fail configuration clearly. |
| `ProviderConfiguration.ollama_base_url` (`OLLAMA_BASE_URL`) | Ollama service base URL | Server-only endpoint; default and model remain configurable. |
| `ProviderConfiguration.ollama_model` (`OLLAMA_MODEL`) | Model name available at the Ollama service | Required for successful Ollama calls; unavailable model maps to safe provider failure. |
| `ProviderConfiguration.openrouter_base_url` (`OPENROUTER_BASE_URL`) | OpenRouter-compatible API base URL | Server-only endpoint, with official API base as default. |
| `ProviderConfiguration.openrouter_model` (`OPENROUTER_MODEL`) | OpenRouter model identifier | Required for successful OpenRouter calls. |
| `ProviderConfiguration.openrouter_api_key` (`OPENROUTER_API_KEY`) | OpenRouter bearer credential | Secret, server-side only; may be absent at startup, but a turn with no key fails safely after the user message is accepted. Never store in logs, UI, API output, or this documentation. |
| `ProviderConfiguration.llm_timeout_seconds` (`LLM_TIMEOUT_SECONDS`) | Provider request timeout | Preserve 30 seconds for this feature; timeout uses the existing provider failure path. |

## Provider message contract

The existing application-level `ChatMessage` has:

- `role`: the role used by the existing conversation history (`user` or `assistant`).
- `content`: message text, in chronological order for the selected owned conversation.

Each adapter maps this ordered sequence into its provider's chat message format. The
provider response is ephemeral until validated as usable, non-empty assistant text. It
does not create a new database entity. On success, the existing assistant `Message` is
persisted on the same protected conversation turn; on provider error, timeout, invalid
response, or lost turn session, no assistant message is added.

## State and ownership

Provider configuration is selected when the application process is configured. There
is no provider-specific conversation state and no runtime per-user/per-conversation
provider selection. Existing conversation ownership and PostgreSQL advisory-lock
semantics are unchanged. The provider receives only the ordered history already
authorized for the selected conversation.
