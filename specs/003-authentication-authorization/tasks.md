# Tasks: Autenticação e autorização

**Input**: Design documents in `/specs/003-authentication-authorization/` (`spec.md`, `plan.md`, `research.md`, `data-model.md`, `contracts/authentication-openapi.yaml`, `quickstart.md`)

**Tests**: Incluídos porque a especificação exige validação unitária, PostgreSQL, API, navegador, regressão, segurança e avaliação guiada.

**Organization**: Cada fase de história entrega um fluxo verificável; toda história tem critérios próprios abaixo.

## Phase 1: Setup

**Purpose**: Preparar dependências e pontos de configuração sem alterar dados existentes.

- [ ] T001 Adicionar `pwdlib[argon2]` às dependências de produção e manter dependências de teste em `backend/pyproject.toml`.
- [ ] T002 [P] Adicionar configurações de origem pública, SMTP, `TRUSTED_PROXY_CIDRS`, chave obrigatória `AUTH_RATE_LIMIT_HMAC_KEY` sem default e políticas de cookie em `backend/app/config.py`.
- [ ] T003 [P] Documentar variáveis de ambiente sem valores secretos; deixar a variável HMAC vazia/indicativa e nunca incluir material de chave em `.env.example`.
- [ ] T004 Configurar fixture de PostgreSQL exclusivo com nome terminado em `_test`, resolução/relato não secreto de host, banco e usuário, e bloqueio de migrations destrutivas fora de teste em `backend/tests/database_test_settings.py` e `backend/tests/conftest.py`.


## Phase 2: Foundational

**Purpose**: Criar infraestrutura comum que bloqueia as histórias até ficar pronta. Não executar migration no banco da aplicação nesta fase.


- [ ] T005 Implementar tipos de domínio, normalização de e-mail, política de senha e erros de autenticação sem dependência de HTTP em `backend/app/domain/accounts.py`.
- [ ] T006 Implementar os modelos SQLAlchemy e relacionamentos conforme as definições canônicas de `data-model.md`: `PendingRegistration.id`, `PendingRegistration.email_normalized`, `PendingRegistration.token_digest`, `PendingRegistration.created_at`, `PendingRegistration.expires_at`, `PendingRegistration.last_sent_at`; `Account.id`, `Account.email_normalized`, `Account.password_hash`, `Account.email_verified_at`, `Account.created_at`; `AuthSession.id`, `AuthSession.account_id`, `AuthSession.token_digest`, `AuthSession.csrf_token_digest`, `AuthSession.created_at`, `AuthSession.last_activity_at`; `AuthRateLimitWindow.id`, `AuthRateLimitWindow.operation`, `AuthRateLimitWindow.scope`, `AuthRateLimitWindow.key_digest`, `AuthRateLimitWindow.window_started_at`, `AuthRateLimitWindow.attempt_count`, `AuthRateLimitWindow.blocked_until`, `AuthRateLimitWindow.expires_at`, em `backend/app/infrastructure/models.py`.
- [ ] T007 [P] Definir portas de repositório de contas, sessões, cadastros pendentes, relógio, entrega de e-mail e rate limit em `backend/app/application/ports.py`.
- [ ] T008 [P] Implementar geração e digest de tokens de sessão, CSRF e verificação, comparação segura e serialização de cookies protegidos em `backend/app/infrastructure/auth_tokens.py`.
- [ ] T009 Criar rotas de autenticação, dependência de conta autenticada, verificação de Origin e tratamento uniforme de erros sem ainda remover as rotas de chat em `backend/app/interfaces/api/auth_routes.py` e `backend/app/interfaces/api/dependencies.py`.
- [ ] T010 [P] Definir a persistência conforme os campos canônicos de `data-model.md`: `Conversation.id`, `Conversation.owner_id`, `Conversation.created_at`, `Conversation.updated_at`, `Conversation.next_sequence`, `Conversation.turn_lock_key`, `Message.id`, `Message.conversation_id`, `Message.sequence_number`, `Message.role`, `Message.content`, `Message.created_at`; o proprietário vem da conta autenticada e `turn_lock_key` deve ser preservada, em `backend/app/infrastructure/repositories.py`.

**Checkpoint**: Base de autenticação, configuração e limites do banco de teste estão prontos; nenhuma história pode usar o banco da aplicação para validar reset.

## Phase 3: User Story 1 — Criar conta e entrar no chat (Priority: P1) 🎯 MVP

**Goal**: Permitir cadastro por e-mail, confirmação por link, definição posterior da senha e login genérico e seguro.

**Independent Test**: Com PostgreSQL de teste, relógio controlado e mailer fake, solicitar cadastro; obter link somente da fixture; confirmar e definir senha; entrar; verificar criação única da conta e ausência de sessão antes do login.

### Tests for User Story 1


- [ ] T011 [P] [US1] Testar normalização do e-mail, política de senha, hash Argon2id e verificação fictícia para conta inexistente em `backend/tests/unit/test_authentication.py`.
- [ ] T012 [P] [US1] Testar cadastro pendente sem senha, digest/expiração de token, consumo único, replay, criação concorrente, UPSERT multiprocesso, redes IPv4 `/32`, IPv6 `/64`, IPv4-mapped IPv6, HMAC separado por operação/escopo, rejeição de chave ausente em produção e ausência de endereço/chave em claro em `backend/tests/integration/test_auth_registration.py`.
- [ ] T013 [P] [US1] Testar contratos de registro, reenvio, verificação e login, respostas genéricas inclusive falha do mailer fake, Origin, rate limit, rejeição de forwarded headers spoofados de peer não confiável, `Forwarded` conflitante ignorado, cadeia confiável válida, cookie, presença das categorias de eventos de autenticação e ausência de segredos nos logs conforme `contracts/authentication-openapi.yaml` em `backend/tests/api/test_auth_api.py`.
- [ ] T014 [P] [US1] Testar o fluxo navegador cadastro → link capturado pela fixture → senha → login; verificar que `GET /api/auth/me` identifica a conta criada e que nenhum token de sessão aparece no corpo JSON, sem rede externa, em `backend/tests/e2e/test_auth_registration_login.py`.

### Implementation for User Story 1


- [ ] T015 [US1] Implementar persistência transacional de cadastro pendente, consumo atômico de link e criação única de conta seguindo os campos canônicos `PendingRegistration.email_normalized`, `PendingRegistration.token_digest`, `PendingRegistration.created_at`, `PendingRegistration.expires_at`, `PendingRegistration.last_sent_at`, `Account.email_normalized`, `Account.password_hash`, `Account.email_verified_at`, `Account.created_at` de `data-model.md` em `backend/app/infrastructure/auth_repository.py`.
- [ ] T016 [P] [US1] Implementar o adaptador SMTP TLS e o mailer fake acessível somente por fixture de teste, sem endpoint de caixa postal, em `backend/app/infrastructure/email_sender.py`.
- [ ] T017 [P] [US1] Implementar hash Argon2id, verificação de senha e caminho de custo comparável quando a conta não existe em `backend/app/infrastructure/password_hashing.py`.
- [ ] T018 [US1] Implementar registro, reenvio, confirmação de link e login; respostas públicas genéricas; limites de 24 horas e senha mínima definida na spec; falha segura de entrega e criação de sessão somente no login em `backend/app/application/authentication.py`.
- [ ] T019 [US1] Implementar contadores PostgreSQL atômicos entre processos, origem respeitando `TRUSTED_PROXY_CIDRS`, agrupamento IPv4 `/32`/IPv6 `/64`, normalização IPv4-mapped IPv6 e HMAC-SHA-256 com `AUTH_RATE_LIMIT_HMAC_KEY` dedicado/obrigatório, seguindo os campos canônicos `AuthRateLimitWindow.operation`, `AuthRateLimitWindow.scope`, `AuthRateLimitWindow.key_digest`, `AuthRateLimitWindow.window_started_at`, `AuthRateLimitWindow.attempt_count`, `AuthRateLimitWindow.blocked_until`, `AuthRateLimitWindow.expires_at` de `data-model.md`, em `backend/app/infrastructure/rate_limiter.py`.
- [ ] T020 [US1] Expor `POST /api/auth/register`, `/api/auth/verification/resend`, `/api/auth/verify-email` e `/api/auth/login` com os status e schemas de `contracts/authentication-openapi.yaml` em `backend/app/interfaces/api/auth_routes.py`.
- [ ] T021 [US1] Criar telas acessíveis de cadastro, confirmação/definição da senha e login, removendo qualquer campo de identidade demonstrativa, em `backend/app/interfaces/web/static/register.html`, `backend/app/interfaces/web/static/verify-email.html` e `backend/app/interfaces/web/static/login.html`.
- [ ] T022 [US1] Integrar as páginas, rotas e dependências de autenticação na aplicação sem emitir sessão no cadastro ou na confirmação em `backend/app/main.py`.
- [ ] T023 [US1] Executar smoke manual de entrega SMTP TLS com caixa de teste, confirmar link e login sem registrar endereço/token/URL, e anotar resultado observado ou pendência em `specs/003-authentication-authorization/quickstart.md`.

**Checkpoint**: Cadastro verificado e login funcionam independentemente do chat e sem revelar existência de conta.

## Phase 4: User Story 2 — Usar o chat sob autorização própria (Priority: P1)

**Goal**: Derivar identidade privada somente da sessão validada e aplicar propriedade às operações de chat existentes.

**Independent Test**: Com duas contas e conversas próprias, listar e ler históricos; provar que cada conta não lê nem envia mensagem à conversa da outra; chamadas sem sessão não retornam conteúdo privado.

### Tests for User Story 2


- [ ] T024 [P] [US2] Testar isolamento de listagem, histórico e envio entre contas e rejeição de chamadas sem sessão em `backend/tests/integration/test_authenticated_conversation_ownership.py`.
- [ ] T025 [P] [US2] Testar que IDs enviados pelo cliente não alteram a identidade derivada da sessão, que recursos alheios não são modificados e que as respostas privadas usam os contratos existentes em `backend/tests/api/test_authenticated_conversation_api.py`.
- [ ] T026 [P] [US2] Adaptar os cenários E2E de chat e histórico para duas contas autenticadas e Fake em `backend/tests/e2e/test_authenticated_chat.py` e `backend/tests/e2e/test_conversation_history.py`.

### Implementation for User Story 2


- [ ] T027 [US2] Proteger listagem, criação de conversa, histórico e envio usando a conta da dependência autenticada; não introduzir alteração/exclusão; seguir `Conversation.owner_id`, `Conversation.turn_lock_key`, `Message.conversation_id`, `Message.sequence_number`, `Message.role`, `Message.content` e `Message.created_at` conforme `data-model.md` em `backend/app/interfaces/api/routes.py` e `backend/app/infrastructure/repositories.py`.
- [ ] T028 [US2] Aplicar consulta por proprietário a cada leitura e escrita de conversa e manter respostas indistinguíveis para inexistente/alheia em `backend/app/application/conversations.py`.
- [ ] T029 [US2] Redirecionar páginas privadas sem sessão ao login e descartar respostas de leitura tardias após logout/401 sem reabrir o chat em `backend/app/interfaces/web/static/app.js`.
- [ ] T030 [US2] Remover `GET /api/demo-users`, aceitação de `X-Demo-User-Id`, seletor e seed demonstrativos; remover somente componentes exclusivos e preservar componentes compartilhados em `backend/app/interfaces/api/routes.py`, `backend/app/interfaces/web/static/app.js`, `backend/app/interfaces/web/static/index.html`, `backend/app/infrastructure/seed.py` e `backend/app/main.py`.
- [ ] T031 [US2] Atualizar regressões de API para sessão real em `backend/tests/api/test_conversation_api.py`, `backend/tests/api/test_conversation_history_api.py`, `backend/tests/api/test_provider_context_isolation.py` e `backend/tests/api/test_missing_openrouter_key.py`.

**Checkpoint**: Operações existentes do chat exigem sessão e respeitam propriedade; o mecanismo demo não pode selecionar usuário.

## Phase 5: User Story 3 — Encerrar e expirar sessões com segurança (Priority: P1)

**Goal**: Implementar sessão de servidor revogável, logout da sessão corrente, expiração ociosa/absoluta e CSRF.

**Independent Test**: Autenticar, confirmar atributos do cookie sem expor token no corpo, usar sessão, fazer logout e provar recusa de replay; com relógio controlado, validar 30 minutos ocioso, 12 horas absolutas e rejeições CSRF sem mutação.

### Tests for User Story 3


- [ ] T032 [P] [US3] Testar sessão múltipla, digest do cookie, digest CSRF, atividade, expiração ociosa/absoluta e revogação somente da sessão corrente em `backend/tests/integration/test_auth_sessions.py`.
- [ ] T033 [P] [US3] Testar atributos HttpOnly/Secure/SameSite/Path, ausência de token nos corpos/logs, CSRF, Origin, logout/replay, corrida logout/criação e respostas privadas tardias em `backend/tests/api/test_auth_session_security.py`.
- [ ] T034 [P] [US3] Testar que a interface redireciona em 401/expiração, permanece no login após logout e descarta resposta privada atrasada em `backend/tests/e2e/test_session_expiry_logout.py`.

### Implementation for User Story 3


- [ ] T035 [US3] Implementar criação, validação, atividade, expiração e revogação seguindo `AuthSession.id`, `AuthSession.account_id`, `AuthSession.token_digest`, `AuthSession.csrf_token_digest`, `AuthSession.created_at`, `AuthSession.last_activity_at` conforme `data-model.md` em `backend/app/infrastructure/auth_repository.py` e `backend/app/application/authentication.py`.
- [ ] T036 [US3] Implementar cookie opaco com flags aprovadas, expiração no servidor, retorno de identidade pública/CSRF em `/api/auth/me` e logout CSRF-protegido conforme contrato em `backend/app/interfaces/api/auth_routes.py` e `backend/app/interfaces/api/schemas.py`.
- [ ] T037 [US3] Serializar criação de conversa e logout pela linha da sessão em transações curtas; criação confirmada após logout deve ser recusada, criação confirmada antes pode permanecer; não envolver chamada ao LLM em transação de autenticação em `backend/app/application/authentication.py` e `backend/app/application/conversations.py`.
- [ ] T038 [US3] Integrar estado de login/logout e tratamento uniforme de 401/CSRF na interface, incluindo foco e anúncios acessíveis para sessão expirada em `backend/app/interfaces/web/static/app.js`, `backend/app/interfaces/web/static/login.html` e `backend/app/interfaces/web/static/styles.css`.

**Checkpoint**: Sessões encerradas/expiradas não autorizam novas operações, e mutações autenticadas exigem CSRF válido.

## Phase 6: User Story 4 — Preservar o chat e as integrações existentes (Priority: P1)

**Goal**: Trocar a propriedade demonstrativa por contas, remover dados legados conforme autorização e preservar provedores, histórico, concorrência e falhas.

**Independent Test**: Em banco `*_test`, semear identidade demo, conversas e mensagens; injetar falha na migration e comprovar rollback total; repetir upgrade e validar remoção, FKs, chave de lock e ausência de seed. Depois, executar regressões autenticadas de provedores e concorrência.

### Tests for User Story 4


- [ ] T039 [P] [US4] Testar upgrade em PostgreSQL `*_test`, rejeição de alvo fora do banco isolado, rollback integral e retry da migration em `backend/tests/integration/test_auth_migration.py`; validação de backup e restauração descartável do banco da aplicação fica na tarefa T051.
- [ ] T040 [P] [US4] Testar associação de conversas a accounts, isolamento, `turn_lock_key` único preservado e exclusão das mensagens/conversas/users demo no upgrade em `backend/tests/integration/test_auth_migration_ownership.py`.
- [ ] T041 [P] [US4] Adaptar testes de falha e concorrência de conversa para autenticação real, incluindo eventos de falha/duração do provedor e ausência de prompt, resposta, credencial e identificadores proibidos nos logs, em `backend/tests/api/test_conversation_concurrency.py`, `backend/tests/api/test_provider_failures.py` e `backend/tests/integration/test_conversation_lock.py`.
- [ ] T042 [P] [US4] Adaptar E2E multiprocesso e falhas de provedor, preservando bloqueio por conversa, progresso de conversas distintas, resposta tardia descartada e Fake em `backend/tests/e2e/conftest.py`, `backend/tests/e2e/test_multi_process_concurrency.py` e `backend/tests/e2e/test_provider_failures.py`.
- [ ] T043 [US4] Testar turno aceito interrompido por logout durante geração: esperar sinal explícito de que o fake provider iniciou, executar logout, liberar o provider e verificar persistência em ordem e acesso após novo login; usar evento/barreira e espera limitada, sem sleep arbitrário, em `backend/tests/e2e/test_authenticated_chat.py`.
- [ ] T044 [US4] Testar turno aceito quando a sessão expira por inatividade durante geração: sincronizar pelo sinal explícito do fake provider, avançar relógio simulado além de 30 minutos, confirmar que nova operação privada recebe 401, liberar o provider e verificar persistência/acesso após novo login; usar espera limitada, sem sleep arbitrário, em `backend/tests/e2e/test_authenticated_chat.py`.
- [ ] T045 [US4] Testar turno aceito quando a sessão alcança 12 horas absolutas durante geração: sincronizar pelo sinal explícito do fake provider, avançar relógio simulado para `created_at + 11h59m`, fazer uma operação autenticada para manter atividade recente, avançar até `created_at + 12h`, confirmar 401 em nova operação privada, liberar o provider e verificar persistência/acesso após novo login; usar espera limitada, sem sleep arbitrário, em `backend/tests/e2e/test_authenticated_chat.py`.

### Implementation for User Story 4


- [ ] T046 [US4] Implementar migration Alembic transacional que cria tabelas de autenticação, remove conversas/mensagens/identidades demonstrativas, troca a FK de `Conversation.owner_id` para `Account.id` e preserva `Conversation.turn_lock_key` conforme `data-model.md` em `backend/alembic/versions/0002_real_authentication.py`.
- [ ] T047 [US4] Remover inicialização e utilitários de seed demo sem apagar volumes ou outros dados fora das tabelas deliberadamente migradas em `backend/app/main.py`, `backend/app/infrastructure/seed.py` e `backend/app/seed_cli.py`.
- [ ] T048 [US4] Preservar o pipeline aceito de mensagem após logout/expiração e as garantias de persistência, falhas, timeouts, adaptadores Fake/Ollama/OpenRouter e medição de latência em `backend/app/application/conversations.py`, `backend/app/infrastructure/repositories.py` e `backend/app/interfaces/api/routes.py`.
- [ ] T049 [US4] Atualizar os testes E2E de fluxo de conversa para criar sessão autenticada sem alterar os critérios do chat em `backend/tests/e2e/test_chat_flow.py`.
- [ ] T050 [US4] Documentar preflight de alvo, autorização explícita imediatamente antes da migration destrutiva, backup restrito, verificação de archive, restore em banco descartável e critérios pós-migration em `specs/003-authentication-authorization/quickstart.md`; não executar upgrade no banco da aplicação sem essa autorização.
- [ ] T051 [US4] Após preflight do host/banco/usuário, validar backup e restauração descartável; executar a migration no banco da aplicação somente após autorização explícita para esse alvo exato e conferir schema, remoção demo, ownership, `turn_lock_key` e saúde da API em `specs/003-authentication-authorization/quickstart.md`.
- [ ] T052 [US4] Executar smoke real autenticado de Ollama com modelo disponível; verificar resposta, persistência, histórico, isolamento e logs redigidos, registrando só evidência observada ou pendência em `specs/003-authentication-authorization/quickstart.md`.
- [ ] T053 [US4] Executar smoke real autenticado de OpenRouter somente após autorização explícita para a chamada potencialmente cobrada; verificar resposta, persistência, histórico, isolamento e ausência de credenciais em UI/respostas/logs, registrando só evidência observada ou pendência em `specs/003-authentication-authorization/quickstart.md`.

**Checkpoint**: Migration validada exclusivamente em banco de teste; histórico e garantias de providers/turnos continuam aprovados por regressão. A migration real depende de backup, validação de restauração e autorização para o alvo exato.

## Phase 7: Polish & Cross-Cutting Concerns

**Purpose**: Validar segurança, usabilidade, documentação e regressão completa sem inventar resultados.
- [ ] T054 [P] Implementar eventos categorizados de autenticação e correlação aleatória sem e-mail, IP, identificadores, senhas, tokens, credenciais ou conteúdo em `backend/app/application/authentication.py`, `backend/app/interfaces/api/auth_routes.py`, `backend/app/infrastructure/llm/fake.py`, `backend/app/infrastructure/llm/ollama.py` e `backend/app/infrastructure/llm/openrouter.py`.
- [ ] T055 [P] Validar labels, teclado, foco, associação de erros e anúncios de status em `backend/tests/e2e/test_auth_accessibility.py`.
- [ ] T056 Verificar manualmente com leitor de tela os formulários de cadastro/login, mensagens de erro, link inválido, reenvio e sessão expirada; registrar leitor, navegador e resultados observados em `specs/003-authentication-authorization/quickstart.md`.
- [ ] T057 Executar avaliação guiada de cadastro (inclui confirmação fake e definição de senha), login e logout; registrar tempos, assistência, conclusão e resultado observado por sessão sem extrapolar a população em `specs/003-authentication-authorization/quickstart.md`.
- [ ] T058 Executar os comandos determinísticos do quickstart exclusivamente contra `TEST_DATABASE_URL` com nome `*_test`; registrar comandos, códigos de saída, contagens e evidências reais sem credenciais em `specs/003-authentication-authorization/quickstart.md`.
- [ ] T059 Conferir correspondência de respostas, schemas, cookie, CSRF, Origin e códigos 401/403/422/429 entre a implementação e `specs/003-authentication-authorization/contracts/authentication-openapi.yaml` em `backend/tests/api/test_auth_api.py`.


## Dependencies & Execution Order

### Phase Dependencies

- **Setup (Phase 1)**: T001–T004; não depende de histórias. T004 deve estar concluída antes de qualquer teste de banco ou migration.
- **Foundational (Phase 2)**: T005–T010 dependem do setup; bloqueiam todas as histórias.
- **User Stories**: as quatro têm prioridade P1. US1 é o primeiro incremento implementável; US2 e US3 precisam dos contratos/contas/sessão estabelecidos em US1. US4 precisa do modelo de conta de US1 e da sessão para regressões. Executar na ordem US1 → US2/US3 → US4, mesmo que tarefas de teste em arquivos distintos possam ser preparadas em paralelo. T051 só pode alcançar o banco da aplicação após backup validado, restore descartável e autorização explícita para o alvo exato; T053 requer autorização de custo própria.
- **Polish**: depende de todas as quatro histórias; avaliações guiadas e resultados de execução só podem ser registrados após observação real.

### User Story Dependencies

- **US1 (P1)**: depende apenas das fases Setup e Foundational; primeiro MVP verificável.
- **US2 (P1)**: depende de US1 para contas e sessão autenticada; mantém as operações atuais do chat.
- **US3 (P1)**: depende da sessão emitida por US1 e da integração de rotas de US2 para proteger todas as mutações privadas.
- **US4 (P1)**: depende do modelo Account de US1 e da autorização de US2; sua migration destrutiva só pode ser aplicada ao banco de aplicação com autorização explícita para o alvo após backup/restauração verificados.

### Parallel Opportunities

- Setup: T002 e T003 podem ocorrer em paralelo; T004 depende da configuração do ambiente de teste.
- Foundation: T007, T008 e T010 podem ocorrer em paralelo depois de T005/T006, respeitando os arquivos separados.
- US1: T011–T014 são testes em arquivos separados; T016 e T017 são adaptadores separados após as portas/modelos. T023 é smoke manual SMTP, sem dependência da suite determinística.
- US2: T024–T026 são testes separados; T027/T028 exigem coordenação porque compartilham o fluxo de conversa/repositório.
- US3: T032–T034 são testes separados; implementação de cookie/sessão e interface pode avançar após os contratos e testes.
- US4: T039–T042 são suítes em arquivos separados. T043–T045 são cenários independentes no mesmo E2E e compartilham o fake provider; alteração da mesma migration/repositório deve ser serializada. T051 é operação destrutiva com gate; T052/T053 são smokes reais separados.
- Polish: T054/T055 validam eventos e acessibilidade automatizada; T056 é inspeção manual com leitor de tela.

## Parallel Example: User Story 1

```text
T011 unit tests: email/password/hash rules
T012 PostgreSQL integration tests: pending registration, rate windows, IPv4/IPv6 grouping and HMAC
T013 API contract/security tests: generic responses, proxy trust and auth event categories
T014 browser E2E: captured email link, post-proof password and login
```

## Implementation Strategy

### MVP First — User Story 1

1. Completar Setup e Foundational, incluindo guarda de banco `*_test`.
2. Implementar e validar cadastro por link, definição posterior de senha e login com mailer fake.
3. Parar no checkpoint e comprovar US1 sem migration destrutiva no banco da aplicação.

### Incremental Delivery

1. US1 entrega conta verificada e login.
2. US2 protege operações atuais do chat e remove identidade demonstrativa da interface/API.
3. US3 completa revogação, expiração, CSRF e comportamento de logout/401.
4. US4 valida migration exclusivamente no banco isolado de testes e regressões determinísticas.
5. T051 executa o reset no banco da aplicação somente após backup validado, restore em alvo descartável e autorização explícita para o alvo exato; os smokes T052/T053 ficam separados.

### Implementation Notes

- Cada campo persistido deve seguir `data-model.md`; T006/T015/T019/T027/T035/T046 citam explicitamente os campos canônicos pertinentes.
- Reutilizar os provedores e o serviço de conversação existentes; não mover autenticação para domínio de LLM.
- A suíte determinística não depende de SMTP real, credenciais de provider, internet, Ollama ou OpenRouter.
- T023, T051, T052 e T053 são validações operacionais separadas; OpenRouter exige autorização antes de chamada com possível custo, e T051 exige autorização destrutiva do banco-alvo.
- Não registrar resultados de testes, migration, restauração ou avaliação guiada antes de executá-los.
- Não executar migration destrutiva no banco da aplicação sem confirmação específica e atual do alvo.
