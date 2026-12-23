# Quickstart: Autenticação e autorização

## Prerequisites

- Docker Compose e Docker disponíveis.
- Dependências de backend e browser E2E instaladas conforme o projeto.
- Um banco PostgreSQL de teste exclusivo cujo nome termine em `_test`.
- O upgrade de autenticação apaga usuários, conversas e mensagens demonstrativos do banco alvo. Faça validação somente no banco dedicado de teste; não use o banco da aplicação para verificar migrations.

## Apply the migration in the dedicated test database

From the repository root:

```sh
docker compose up -d postgres
```

From `backend/`, configure the dedicated test database and apply the migration:

```sh
export TEST_DATABASE_URL='postgresql+psycopg://app:app@localhost:5432/whatsapp_ai_test'
export DATABASE_URL="$TEST_DATABASE_URL"
alembic upgrade head
```

Expected: the schema contains accounts and server-side sessions; old demonstration users, conversations, and messages are removed; conversation turn-lock keys remain database-generated and unique. No demo users are reseeded on application startup.

## Run deterministic tests

From `backend/`:

```sh
export TEST_DATABASE_URL='postgresql+psycopg://app:app@localhost:5432/whatsapp_ai_test'
export DATABASE_URL="$TEST_DATABASE_URL"
export LLM_PROVIDER=fake
python -m pytest -q -p no:cacheprovider
```

Expected coverage includes unit password/session rules, PostgreSQL migration and session lifecycle, API auth and authorization, browser registration/login/logout, and feature 001/002 chat/provider regressions. Tests must not call real providers or require a paid key.

## Browser acceptance walkthrough

1. Open the application and confirm unauthenticated navigation reaches the login page.
2. Register with a unique email and a password of at least 12 characters. The browser receives a protected session cookie; response JSON contains no session identifier.
3. Reload the page, confirm the user remains authenticated, create a conversation, and send a message through the fake provider.
4. Register/login as a second account in a separate browser context and confirm it cannot see the first account's conversation or messages.
5. Sign out in the first context; replay the previous cookie and confirm private API calls return `401` and the UI redirects to login.
6. Use controlled test time to validate idle expiry after 30 minutes and absolute expiry after 12 hours even with activity.
7. Send mutations without a valid CSRF token and confirm they are rejected without changing data.

## Guided usability evaluation

Run this evaluation with `LLM_PROVIDER=fake` in a clean browser profile, without an authenticated session. The evaluator reads one task prompt at a time and does not demonstrate the UI or give additional instructions. Any help beyond the prompt counts as assistance.

1. **Register** with a new test email and valid password. Stop the timer when the UI confirms the account and shows the authenticated state.
2. **Login** after signing out, using the account just created. Stop the timer when the private chat is visible.
3. **Logout** using the visible action. Stop the timer when the UI returns to login and a subsequent private chat navigation is refused.

Start each timer after reading its prompt. Record each duration and whether assistance occurred. A session passes only when all three flows complete without assistance and each takes no more than 2 minutes. Report only sessions actually conducted; do not infer a population percentage or fill in results before evaluation.

| Anonymous session ID | Register (time / assisted) | Login (time / assisted) | Logout (time / assisted) | Session result |
|---|---|---|---|---|
| *(fill after a real session)* |  |  |  |  |

## Expected security evidence

- Login failure is generic for both unknown email and wrong password.
- Session cookie attributes include `HttpOnly`, `Secure` on HTTPS, `SameSite=Lax`, host-only scope and `Path=/`.
- The raw session token, password, CSRF token and email are absent from application logs; raw session token is absent from JSON and rendered pages.
- A client-supplied demo user ID/header does not establish identity.
- Account ownership failures reveal no conversation content and do not alter foreign resources.
- Provider latency and failure events remain available without message content or provider credentials.
