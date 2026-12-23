# Tasks: Autenticação e autorização

**Input**: Design documents from `/specs/003-authentication-authorization/`

**Prerequisites**: `plan.md` e `spec.md` obrigatórios; `research.md`, `data-model.md`, `contracts/` e `quickstart.md` disponíveis.

**Tests**: Incluídos porque o plano exige testes unitários, PostgreSQL, API, browser E2E e regressões das features 001/002. Escrever cenários antes da implementação correspondente e preservá-los em caso de falha.

**Organization**: Tarefas agrupadas pelas histórias de usuário da spec para manter rastreabilidade e checkpoints independentes.

## Format: `[ID] [P?] [Story] Description`

- **[P]**: pode executar em paralelo por usar arquivos distintos e não depender de tarefa incompleta.
- **[Story]**: história da spec atendida pela tarefa.
- Cada tarefa aponta os arquivos exatos de implementação, teste ou documentação.

## Phase 1: Setup

**Purpose**: Preparar a dependência de hashing e a configuração de origem/cookie sem alterar comportamento ainda.

- [ ] T001 Add `pwdlib[argon2]`, `APP_ORIGIN` default para desenvolvimento e documentação das flags de cookie em `backend/pyproject.toml`, `backend/app/config.py` e `.env.example`.

## Phase 2: Foundational

**Purpose**: Fornecer relógio e dados de teste reutilizáveis para sessões autenticadas e testes PostgreSQL isolados.

- [ ] T002 Add fixtures de relógio controlável, conta autenticada e cliente com cookie em `backend/tests/conftest.py`, sem substituir a proteção existente que exige banco `*_test`.

**Checkpoint**: testes de auth podem usar tempo previsível e banco de teste; as histórias podem começar.

## Phase 3: User Story 1 - Criar conta e entrar no chat (Priority: P1) 🎯 MVP

**Goal**: Criar conta com e-mail único, autenticar com senha, receber uma sessão protegida e usar a identidade validada pelo servidor.

**Independent Test**: Cadastrar uma conta, fazer login, recarregar a página, consultar a identidade corrente e confirmar que o cookie de sessão não aparece no JSON, HTML ou logs.

### Tests for User Story 1

> Escrever estes testes antes da implementação e confirmar que falham pelo comportamento ausente.

- [ ] T003 [P] [US1] Add testes unitários para normalização de e-mail, senha mínima e mensagens genéricas de autenticação em `backend/tests/unit/test_authentication.py`.
- [ ] T004 [P] [US1] Add teste de migration que cria usuários/conversas/mensagens demonstrativos, aplica o upgrade e exige reset dos registros, FK de conta e preservação de `turn_lock_key` em `backend/tests/integration/test_auth_migration.py`.
- [ ] T005 [P] [US1] Add testes de contrato da API para cadastro, e-mail duplicado, login válido/inválido, sessão atual e atributos de cookie em `backend/tests/api/test_auth_api.py`.
- [ ] T006 [P] [US1] Add teste de navegador para cadastro, login, recarga autenticada e redirecionamento inicial em `backend/tests/e2e/test_auth_flow.py`.

### Implementation for User Story 1

- [ ] T007 [US1] Add os modelos `Account` e `AuthSession` e a migration aprovada de reset em `backend/app/infrastructure/models.py` e `backend/alembic/versions/0002_real_authentication.py`; definir `Account.id`, `Account.email_normalized`, `Account.password_hash`, `Account.created_at`, `AuthSession.id`, `AuthSession.account_id`, `AuthSession.token_digest`, `AuthSession.csrf_token_digest`, `AuthSession.created_at` e `AuthSession.last_activity_at` conforme as definições canônicas de `specs/003-authentication-authorization/data-model.md` (§Account e §AuthSession); apagar conversas/mensagens antes de `demo_users`, trocar FK de `Conversation.owner_id` para `Account.id`, remover o seed demonstrativo do startup em `backend/app/infrastructure/seed.py` e `backend/app/main.py`, e remover a CLI exclusiva de seed em `backend/app/seed_cli.py`.
- [ ] T008 [US1] Implementar regras de conta/e-mail e hash/verify Argon2id em `backend/app/domain/accounts.py` e `backend/app/infrastructure/password_hashing.py`, mantendo `Account.email_normalized` e `Account.password_hash` conforme `specs/003-authentication-authorization/data-model.md` (§Account) e a senha mínima da spec.
- [ ] T009 [US1] Implementar portas, repositório e casos de uso para cadastro, login, emissão de token opaco, digest de sessão e resolução da conta em `backend/app/application/ports.py`, `backend/app/application/authentication.py` e `backend/app/infrastructure/auth_repository.py`, usando `AuthSession.account_id`, `AuthSession.token_digest`, `AuthSession.csrf_token_digest`, `AuthSession.created_at` e `AuthSession.last_activity_at` conforme `specs/003-authentication-authorization/data-model.md` (§AuthSession).
- [ ] T010 [US1] Implementar `POST /api/auth/register`, `POST /api/auth/login` e `GET /api/auth/me` em `backend/app/interfaces/api/auth_routes.py`, compor dependências em `backend/app/main.py` e validar origem; emitir apenas cookie `HttpOnly`, `Secure` em HTTPS e `SameSite=Lax`, sem token de sessão em corpo de resposta.
- [ ] T011 [US1] Criar telas de cadastro/login e substituir a entrada demonstrativa pelo fluxo de conta em `backend/app/interfaces/web/static/register.html`, `backend/app/interfaces/web/static/login.html`, `backend/app/interfaces/web/static/index.html` e `backend/app/interfaces/web/static/app.js`.

**Checkpoint**: cadastro e login funcionam com PostgreSQL, falhas não enumeram credenciais e o browser mantém identidade por cookie protegido.

## Phase 4: User Story 2 - Usar o chat sob autorização própria (Priority: P1)

**Goal**: Remover a identidade demonstrativa das operações privadas e permitir acesso somente às conversas da conta autenticada.

**Independent Test**: Com duas contas, criar e continuar conversas distintas; a segunda conta recebe `404` ao consultar conversa alheia e nenhum conteúdo ou mutação vaza.

### Tests for User Story 2

> Escrever estes testes antes dos ajustes de autorização e interface.

- [ ] T012 [P] [US2] Add testes de API para `401` sem sessão, `404` em recurso alheio, ignorar IDs enviados pelo cliente, confirmar que `GET /api/demo-users` não está disponível e preservar histórico em `backend/tests/api/test_conversation_ownership.py`.
- [ ] T013 [P] [US2] Add regressão de integração que verifica propriedade por conta e ausência de acesso cruzado a conversas/mensagens em `backend/tests/integration/test_conversation_ownership.py`.
- [ ] T014 [P] [US2] Add E2E com duas contas, listas e históricos independentes, retomada da conversa após recarga e tentativa de URL alheia em `backend/tests/e2e/test_authenticated_chat.py`.

### Implementation for User Story 2

- [ ] T015 [US2] Adaptar consultas e rotas de conversa para receber somente o `account_id` autenticado e preservar 404 para conversa alheia em `backend/app/infrastructure/repositories.py`, `backend/app/application/conversations.py` e `backend/app/interfaces/api/routes.py`; remover `GET /api/demo-users`, `list_demo_users` e o tratamento do header `X-Demo-User-Id` em `backend/app/interfaces/api/routes.py`, `backend/app/interfaces/api/schemas.py`, `backend/app/application/conversations.py`, `backend/app/application/ports.py` e `backend/app/infrastructure/repositories.py`; manter `Conversation.id`, `Conversation.owner_id`, `Conversation.created_at`, `Conversation.updated_at`, `Conversation.next_sequence` e `Conversation.turn_lock_key` conforme `specs/003-authentication-authorization/data-model.md` (§Conversation), e manter `Message.id`, `Message.conversation_id`, `Message.sequence_number`, `Message.role`, `Message.content` e `Message.created_at` conforme `specs/003-authentication-authorization/data-model.md` (§Message).
- [ ] T016 [US2] Integrar o chat autenticado à interface, carregar conversas da conta corrente e remover o seletor de identidade, chamadas a `/api/demo-users` e envio de `X-Demo-User-Id` em `backend/app/interfaces/web/static/app.js` e `backend/app/interfaces/web/static/index.html`, preservando controles compartilhados do chat.

**Checkpoint**: API e interface usam exclusivamente a conta de sessão; histórico próprio permanece ordenado e recurso alheio não é revelado.

## Phase 5: User Story 3 - Encerrar e expirar sessões com segurança (Priority: P1)

**Goal**: Revogar sessão no logout, aplicar os limites de 30 minutos/12 horas no servidor e rejeitar reuso e mutações sem CSRF válido.

**Independent Test**: Encerrar uma sessão e reproduzir seu cookie; validar expiração com relógio controlado nos dois limites; confirmar que uma mutação sem CSRF não altera dados.

### Tests for User Story 3

> Escrever estes testes antes da implementação de logout e proteção de mutações.

- [ ] T017 [P] [US3] Add testes unitários para fronteiras de inatividade, limite absoluto, atualização de atividade e token CSRF em `backend/tests/unit/test_auth_sessions.py`.
- [ ] T018 [P] [US3] Add testes de API para logout, cookie reutilizado, sessão expirada, falta/erro de CSRF e `Origin` rejeitada em `backend/tests/api/test_auth_sessions_api.py`.
- [ ] T019 [P] [US3] Add E2E para logout em múltiplas abas, redirect após expiração e recusa de cookie revogado em `backend/tests/e2e/test_session_lifecycle.py`.

### Implementation for User Story 3

- [ ] T020 [US3] Implementar validação server-side dos prazos de `AuthSession.created_at` e `AuthSession.last_activity_at`, renovação de atividade, recusa de token expirado e revogação atômica em `backend/app/application/authentication.py` e `backend/app/infrastructure/auth_repository.py`, conforme `specs/003-authentication-authorization/data-model.md` (§AuthSession).
- [ ] T021 [US3] Implementar `POST /api/auth/logout` para revogar a linha de sessão e expirar o cookie no mesmo fluxo em `backend/app/interfaces/api/auth_routes.py` e `backend/app/application/authentication.py`.
- [ ] T022 [US3] Exigir token sincronizador e validação de origem em mutações autenticadas sem expor o identificador da sessão em `backend/app/interfaces/api/auth_routes.py`, `backend/app/interfaces/api/routes.py` e `backend/app/interfaces/api/schemas.py`.
- [ ] T023 [US3] Adicionar ação visível de logout, tratamento de `401` e retorno à tela de login quando sessão expirar em `backend/app/interfaces/web/static/app.js`, `backend/app/interfaces/web/static/index.html` e `backend/app/interfaces/web/static/styles.css`.

**Checkpoint**: logout e expiração invalidam estado no servidor; cookie antigo e mutações CSRF não autorizadas não restauram nem alteram acesso.

## Phase 6: User Story 4 - Preservar o chat e as integrações existentes (Priority: P1)

**Goal**: Conservar histórico, concorrência, providers Fake/Ollama/OpenRouter, falhas e observabilidade depois da troca de identidade.

**Independent Test**: Rodar regressões com sessões autenticadas, banco de teste e Fake; provar contexto isolado, conflito `409`, descarte de resposta tardia e ausência de segredos nos logs.

### Tests for User Story 4

> Escrever/adaptar os testes de regressão antes de corrigir qualquer divergência.

- [ ] T024 [P] [US4] Adaptar regressões de contexto de provedor, falha/timeout e histórico para sessões autenticadas em `backend/tests/api/test_provider_context_isolation.py`, `backend/tests/api/test_provider_failures.py` e `backend/tests/api/test_conversation_history_api.py`.
- [ ] T025 [P] [US4] Adaptar testes de `409`, progresso de conversas distintas e perda de sessão PostgreSQL para identidade de conta em `backend/tests/api/test_conversation_concurrency.py`, `backend/tests/integration/test_conversation_lock.py` e `backend/tests/e2e/test_multi_process_concurrency.py`.
- [ ] T026 [P] [US4] Add testes de requisitos de logs de autenticação e preservação de `llm_provider_call` sem senha, e-mail, token, cookie ou conteúdo em `backend/tests/api/test_auth_observability.py`.

### Implementation for User Story 4

- [ ] T027 [US4] Atualizar fixtures e clientes para criar contas/sessões, removendo dependências de `GET /api/demo-users` e `X-Demo-User-Id` sem enfraquecer as assertions de histórico, concorrência ou falha em `backend/tests/api/test_conversation_api.py`, `backend/tests/api/test_conversation_concurrency.py`, `backend/tests/api/test_conversation_history_api.py`, `backend/tests/api/test_missing_openrouter_key.py`, `backend/tests/api/test_provider_context_isolation.py`, `backend/tests/api/test_provider_failures.py`, `backend/tests/integration/test_conversation_lock.py`, `backend/tests/e2e/conftest.py` e `backend/tests/e2e/test_multi_process_concurrency.py`.
- [ ] T028 [US4] Registrar eventos categorizados de sucesso/falha de auth sem PII ou segredo e preservar os eventos de duração/falha dos provedores em `backend/app/application/authentication.py`, `backend/app/interfaces/api/auth_routes.py` e `backend/app/application/conversations.py`.

**Checkpoint**: suíte de regressão confirma que autenticação não muda as garantias de chat, providers, concorrência ou latência.

## Phase 7: Polish & Cross-Cutting Acceptance

**Purpose**: Validar reset e aplicação completa em banco isolado e registrar evidências observadas.

- [ ] T029 Executar migrations e suíte determinística completa com `LLM_PROVIDER=fake` e banco exclusivo `*_test`, incluindo Playwright e regressões das features 001/002, e registrar comandos/contagens reais em `specs/003-authentication-authorization/quickstart.md`.
- [ ] T030 Conduzir sessões reais da avaliação guiada de cadastro, login e logout nas condições e cenários de `specs/003-authentication-authorization/quickstart.md`; medir separadamente cada fluxo, registrar somente participantes/sessões observados, tempo e assistência, e aprovar cada sessão somente se os três fluxos forem concluídos sem ajuda e cada um durar até 2 minutos.
- [ ] T031 Revisar `specs/003-authentication-authorization/quickstart.md`, `contracts/authentication-openapi.yaml`, `data-model.md` e `tasks.md` contra resultados observados, registrando reset destrutivo, limitações de downgrade e itens não executados sem inferir aprovação.

## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: sem dependências; instala/configura o único pacote novo e a origem pública.
- **Foundational (Phase 2)**: depende de Setup; disponibiliza fixtures de tempo, conta e cookie.
- **US1 (Phase 3)**: depende da Foundation; implementa cadastro, login, migration aprovada e início de sessão.
- **US2 (Phase 4)**: depende de US1; troca todos os caminhos de identidade demonstrativa por sessão e prova propriedade.
- **US3 (Phase 5)**: depende de US1 e US2; encerra/revoga sessões e aplica CSRF às operações privadas do chat.
- **US4 (Phase 6)**: depende de US1–US3; revalida as invariantes de providers, histórico, concorrência e observabilidade.
- **Polish (Phase 7)**: depende de todas as histórias desejadas; executa migration/testes somente em banco `*_test` e conduz a avaliação guiada após os fluxos de interface concluídos.

### User Story Dependencies

- **US1 (P1)**: pode iniciar após Phase 2; entrega cadastro e login verificáveis.
- **US2 (P1)**: depende de US1 porque a fronteira precisa resolver uma conta autenticada antes de autorizar conversa.
- **US3 (P1)**: depende de US1/US2 porque logout, expiração e CSRF protegem sessões já usadas pela API e browser do chat.
- **US4 (P1)**: depende de US1–US3 para migrar as regressões e comprovar todas as garantias herdadas.

### Parallel Opportunities

- T003–T006 podem ser escritos em paralelo em arquivos de teste distintos.
- T012–T014 podem ser escritos em paralelo; T015 remove a rota e o caminho backend de identidade demonstrativa, e deve preceder T016, que remove o seletor e o cliente demonstrativo.
- T017–T019 podem ser escritos em paralelo; T020–T022 devem preceder os fluxos E2E atualizados em T023.
- T024–T026 podem ser escritos em paralelo; T027/028 começam depois dos testes de regressão.
- Histórias não são independentes: US2 depende de US1; US3 depende de US2; US4 depende das anteriores.

## Parallel Examples

### User Story 1

```text
T003 unit tests: email and password rules
T004 integration test: destructive migration/reset
T005 API tests: register/login/current session
T006 E2E test: registration and login
```

### User Story 2

```text
T012 API ownership tests
T013 PostgreSQL ownership tests
T014 browser tests for two accounts/history
```

### User Story 3

```text
T017 unit tests for time boundaries and CSRF rules
T018 API tests for logout, replay, and CSRF rejection
T019 browser tests for logout and expired session
```

### User Story 4

```text
T024 provider/history API regression tests
T025 PostgreSQL and multi-process lock regressions
T026 authentication-log privacy tests
```

## Implementation Strategy

### MVP First (User Story 1)

1. Complete Setup and Foundational fixture tasks.
2. Write and run the failing US1 unit, migration, API, and browser tests.
3. Implement account/session persistence, password hash, register/login and first UI.
4. Validate the US1 independent test in a dedicated `*_test` database.
5. Continue to US2–US4 before declaring the feature accepted; the full authentication cutover is not complete after US1 alone.

### Incremental Delivery

1. US1 delivers account creation/login and session identity.
2. US2 replaces demo identity across chat resources and proves ownership isolation.
3. US3 adds server-side logout/expiry and CSRF protection.
4. US4 runs the provider, concurrency, history and observability regression set.
5. Phase 7 runs T029 first, then T030, and T031 last because these tasks validate and update the same quickstart evidence; record only actual outcomes and never run the destructive migration against an unintended database.

## Notes

- Todas as tarefas começam `[ ]`; implementação e evidências ainda não foram executadas.
- `[P]` indica arquivos distintos e ausência de dependência pendente.
- Referências a `data-model.md` em tarefas de implementação são canônicas para campos e restrições; tarefas não duplicam os limites dos campos.
- A migration apaga dados demonstrativos de forma irreversível; testes devem usar banco isolado `*_test`.
