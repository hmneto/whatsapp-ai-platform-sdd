# Implementation Plan: Autenticação e autorização

**Branch**: `003-authentication-authorization` | **Date**: 2026-12-22 | **Spec**: [spec.md](./spec.md)

## Summary

Substituir a identidade demonstrativa por contas de e-mail verificadas, senhas definidas pelo titular após abrir link temporário e sessões web protegidas. A aplicação autoriza recursos pela sessão validada, limita tentativas em PostgreSQL, impede CSRF e registra eventos de autenticação sem dados pessoais/segredos. Uma migration destrutiva migra o schema após validação e autorização operacional do alvo. O chat e os adaptadores de IA continuam independentes da autenticação.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL, `pwdlib[argon2]` para hash de senha e adaptador de e-mail SMTP via biblioteca padrão. Não adicionar framework de autenticação, fila ou serviço externo de rate limiting.

**Storage**: PostgreSQL existente para contas verificadas, cadastros pendentes sem senha, sessões, desafios de e-mail e janelas temporárias de limite. Conversas passam a apontar para contas.

**Testing**: Pytest para regras, APIs e banco; Playwright para fluxos de navegador; PostgreSQL isolado de teste para migrations e concorrência.

**Target Platform**: Aplicação web/API existente em Docker Compose local e serviço Linux.

**Project Type**: Monólito modular com interface web estática, API, aplicação, domínio e infraestrutura.

**Performance Goals**: Não foi definido um SLO de autenticação. O limite de 30 segundos de chamadas ao LLM e as medições de latência existentes permanecem inalterados.

**Constraints**: Cookie de sessão somente de transporte, protegido com `HttpOnly`, `Secure` em HTTPS, `SameSite=Lax`, `Path=/` e sem atributo `Domain`; estado e revogação validados no servidor. As sessões expiram após 30 minutos sem atividade ou 12 horas absolutas. Dados demonstrativos existentes são removidos pela migration autorizada. Testes não acessam provedores pagos.

**Scale/Scope**: MVP para o chat atual, sem alvo de usuários simultâneos, papéis, autenticação social, recuperação de senha ou MFA. Entrega real de e-mail é necessária; testes usam mailer fake sem rede.

## Constitution Check

*Gate: reviewed before Phase 0 research and again after Phase 1 design.*

| Principle | Gate result | Plan evidence |
|---|---|---|
| I. Spec-Driven Development | Pass | Cadastro, sessão, isolamento, reset de dados legados e preservação do chat têm requisitos e cenários verificáveis. |
| II. Incremental Development | Pass | Reutiliza PostgreSQL, FastAPI e as camadas existentes; adiciona somente hash de senha e tabelas de conta/sessão necessárias. |
| III. Modular Architecture | Pass | A fronteira HTTP valida sessão e resolve a conta; `ConversationService` recebe somente o UUID proprietário e continua sem depender de cookies. |
| IV. AI Engineering | Pass | Autenticação não delega autorização a LLMs; os resultados dos provedores permanecem validados pelo fluxo atual. |
| V. Quality and Testing | Pass | Testes de regras, migration, API, browser E2E, confirmação de e-mail, limites e regressões usam PostgreSQL isolado, relógio controlado e mailer/provider fake. |
| VI. Security and Reliability | Pass | Senha só é definida após prova do e-mail; sessão revogável, autorização por propriedade, CSRF, limites entre processos e logs sem PII/segredos. |
| VII. Observability | Pass | Eventos de auth usam correlação aleatória; e-mail, IP, IDs, tokens, credenciais e mensagens não são registrados. |
| VIII. Verifiable Learning | Pass | Research, modelo, contrato e quickstart registram decisões, alternativas, riscos e validação reproduzível. |

**Gate note**: a exclusão de dados demonstrativos é destrutiva e foi aprovada explicitamente na clarificação de `spec.md`. O downgrade poderá recriar a estrutura demonstrativa, mas não restaurará conversas apagadas; isso será documentado antes de execução.

## Phase 0: Research

As decisões e alternativas estão registradas em [research.md](./research.md): hash, prova do e-mail antes da senha, SMTP com fake, sessões, CSRF, rate limits, logs redigidos e migration destrutiva.

## Phase 1: Design and Contracts

### Architecture

1. **Cadastro e prova de e-mail**: `POST /api/auth/register` recebe apenas e-mail normalizado. Criar no máximo um `PendingRegistration` por e-mail, sem senha e sem conta ativa; responder sempre `202` com corpo fixo, exista conta ou não. Um token aleatório de 256 bits é enviado em link de uso único com validade de 24h; armazenar somente digest. Após validar e consumir atomicamente o token, a página permite definir senha de pelo menos 12 caracteres e cria a conta com hash Argon2id. Reenvio invalida token anterior e usa o mesmo status/corpo genérico.
2. **Proteção do link**: incluir o token na parte fragmento do URL de confirmação para não transmiti-lo em requisição GET, referrer ou access log. A página remove o fragmento imediatamente e envia token+senha somente no POST de confirmação. Usar `Cache-Control: no-store`, `Referrer-Policy: no-referrer` e nenhum script de terceiros nessa página. Não registrar corpo de POST.
3. **Entrega de e-mail**: uma porta `EmailSender` separa a aplicação do SMTP. O adaptador SMTP usa TLS e configuração por segredo de ambiente; o fake captura mensagens apenas em testes, sem endpoint de inspeção na aplicação. Falha de entrega mantém resposta pública genérica, registra somente categoria/correlação e permite reenvio dentro dos limites. Não introduzir fila ou provedor específico.
4. **Conta e login**: somente criar `Account` após confirmação válida e senha escolhida no formulário pós-link. Normalizar e-mail segundo regra atual e impor unicidade no banco. Login para conta inexistente, não verificada ou senha errada usa status/corpo genérico; executar verificação Argon2id fictícia nos casos sem hash para reduzir diferença temporal.
5. **Sessão web**: após login verificado, emitir token opaco aleatório de alta entropia em cookie `HttpOnly`, `Secure` em HTTPS, `SameSite=Lax`, `Path=/`, sem `Domain`; persistir só digest. Múltiplas sessões independentes são permitidas; logout revoga só a corrente. Idle 30m e absoluto 12h são avaliados no servidor.
6. **CSRF e origem**: token sincronizador vinculado à sessão em mutações autenticadas; validar origem nas operações públicas que alteram estado (cadastro, login, confirmação e reenvio). `SameSite=Lax` é defesa adicional.
7. **Rate limiting e origem de rede**: PostgreSQL é a fonte compartilhada entre processos. Sem proxy confiável configurado, usar somente o peer do socket e ignorar `X-Forwarded-For`. Com proxy configurado, usar exclusivamente `X-Forwarded-For` quando o peer imediato pertencer a `TRUSTED_PROXY_CIDRS`; ignorar sempre `Forwarded`. O proxy confiável deve remover o header recebido do cliente e construir a cadeia com os peers observados. Caminhar a cadeia da direita para a esquerda até o primeiro endereço não confiável. Cabeçalho ausente, duplicado ou malformado não fornece identidade de origem; usar o peer como fallback e registrar somente categoria. Canonicalizar IPv4 como rede `/32` e IPv6 como rede `/64`; normalizar IPv4-mapped IPv6 para IPv4 antes do agrupamento. Gerar HMAC-SHA-256 distinto por operação e escopo (`email` ou `source_network`) sobre valor canonicalizado e prefixo de domínio/versionamento `whatsapp-ai-platform:auth-rate-limit:v1:<operation>:<scope>:<canonical-value>`. `AUTH_RATE_LIMIT_HMAC_KEY` é segredo dedicado, obrigatório em produção, com ao menos 32 bytes aleatórios de CSPRNG, sem default, injetado por secret store/ambiente protegido e nunca registrado; não reutilizar para sessão, CSRF ou outros fins. Todas as instâncias/workers precisam usar a mesma versão da chave. Persistir apenas digest. Rotacionar a chave deixa de reconhecer os buckets anteriores e reinicia limites ativos; coordenar a rotação entre workers, evitando versões simultâneas, como mudança operacional consciente, sem fallback para chave padrão. UPSERT atômico com janela e expiração. Política MVP proposta: login, 5 falhas/e-mail/15 min e cooldown 15 min; agregado de 30 tentativas/rede canonicalizada/15 min. Cadastro/reenvio: uma mensagem/e-mail/5 min, no máximo 5/h, agregado 20 requests/rede/h. Sem bloqueio permanente; resposta pública genérica e `429` quando limite está ativo. Valores são política inicial ajustável, não padrão universal.
8. **Autorização e concorrência com logout**: dependência HTTP resolve conta validada. Criação e logout serializam pela linha da sessão em transações curtas: logout confirmado primeiro implica recusa da criação; criação commitada primeiro persiste. Leituras tardias são descartadas pela UI. Mensagem já aceita conclui no pipeline próprio após logout, sem transação de auth aberta durante o LLM.
9. **Interface e logs**: ao receber 401, redirecionar ao login; respostas privadas tardias nunca reabrem o chat. Formulários e avisos cumprem FR-024. Eventos categorizados usam request ID aleatório e excluem e-mail, IP, IDs de conta/sessão, senha, token de verificação, CSRF, credenciais de provider e conteúdo.
10. **Remoção demonstrativa/reset**: migration remove conversas/mensagens demonstrativas antes de identidades demo, troca FK de owner para accounts e preserva turn_lock_key; remove endpoint/header/seletor/seed e componentes exclusivos, mantendo compartilhados.

### Migration and Data Reset

- Upgrade Alembic no PostgreSQL deve ser transacional: reset e mudança de schema no mesmo upgrade; versão Alembic e registros permanecem consistentes se houver falha. Reexecutar após rollback deve ser seguro pelo mecanismo Alembic.
- Em banco exclusivamente `*_test`, preparar demo users/conversas/mensagens e verificar exclusão, FKs, ausência de seed e `turn_lock_key` preservada. Um guard de teste verifica host e nome do banco antes de aplicar reset.
- Não usar banco da aplicação para validar migration. Antes da execução destrutiva no banco da aplicação: conferir host/nome/usuário; criar backup restrito; verificar o arquivo; restaurar em banco descartável e validar schema/contagens; obter autorização explícita para aquele alvo; somente então executar.
- Migration remove conversas (cascade messages) e depois demo users, cria accounts, pending registrations, sessions e buckets de rate limit, remove demo table e troca `conversations.owner_id` para `accounts.id`. Não apagar volume inteiro.
- Remover `seed_demo_users()`. Accounts só surgem depois da confirmação; conversas novas recebem owner autenticado. Testes devem provar ausência de dados legados e associação cruzada após upgrade.
- Downgrade pode recriar schema demo vazio, sem restaurar conteúdo. Falha de upgrade deve rollback completa; após corrigir a causa, repetir Alembic deve chegar ao mesmo schema final. Backups ficam fora do repositório, com acesso/retenção limitados.

### API and Browser Decisions

- `POST /api/auth/register`: recebe e-mail somente; responde `202` e corpo fixo independente da existência da conta. Envia link somente para endereço elegível; não cria conta, senha nem sessão.
- `POST /api/auth/verification/resend`: recebe e-mail, aplica limites por endereço/rede, invalida link anterior e responde `202` com corpo fixo sem confirmar elegibilidade.
- `POST /api/auth/verify-email`: recebe token e senha escolhida depois do link; token válido, não expirado e não usado cria account+password_hash numa transação e responde sem criar sessão. Inválido/expirado/usado retorna erro genérico; token nunca é registrado.
- `POST /api/auth/login`: somente conta verificada e credenciais válidas criam sessão; erro genérico para e-mail ausente, não verificado ou senha errada.
- `GET /api/auth/me`: retorna identidade pública e token CSRF, sem identificador da sessão.
- `POST /api/auth/logout`: requer sessão válida e CSRF, revoga apenas sessão corrente e expira cookie. O mesmo cookie recebe `401` depois.
- Não existe `GET /api/demo-users` nem rota compatível com `X-Demo-User-Id`; remover seletores e chamadas demonstrativas e seus componentes exclusivos. Preservar componentes compartilhados de chat, histórico e provedores.
- As operações privadas do chat permanecem limitadas a listar/criar conversas, consultar histórico e enviar mensagens. Não acrescentar operações de alteração ou exclusão.
- A interface oferece cadastro por e-mail, página de definição de senha pós-link, login e ação de logout. A página do chat exige sessão; 401 redireciona para login com aviso acessível.
- Links vencidos/usados exibem mensagem genérica e permitem reenvio sem revelar estado; formulário exige nova senha após link válido.
- Requisições mutáveis autenticadas exigem token CSRF; requisições públicas de estado verificam Origin. Sem sessão, API retorna `401`; navegação privada redireciona.

Detalhes de schema e contratos estão em [data-model.md](./data-model.md) e [contracts/authentication-openapi.yaml](./contracts/authentication-openapi.yaml).

### Testing Strategy

- **Unit**: normalização de e-mail, senha mínima, Argon2id, digests de sessão/verification, ciclo pending→verified, expiração, limites e erros genéricos.
- **Integration/PostgreSQL**: cadastro concorrente, consumo único/expiração/reenvio com invalidação, limites multi-process, criação/revogação de sessão, corrida logout/create, migration atomicidade/falha/retry, reset/ownership/turn_lock_key.
- **API**: registro/reenvio indistinguíveis para e-mail conhecido/desconhecido; verify-link + senha pós-link; token expirado/replay; 429; login não verificado genérico; cookie/CSRF/401/404; nenhuma PII/token/IP nos logs.
- **E2E/browser**: mailer fake capturado pela fixture; requisitar link, extraí-lo apenas na fixture, abrir, definir senha, login, chat Fake, logout, corridas e avisos acessíveis. Não criar endpoint público de caixa de entrada.
- **Auth durante turno**: cobrir em casos independentes logout, expiração ociosa e expiração absoluta ocorrendo depois que o fake provider sinaliza início da geração. Sincronizar com evento/barreira explícita, usar relógio controlado nos dois casos de expiração e waits limitados; não usar sleeps arbitrários. No cenário absoluto, renovar a atividade perto de `created_at + 12h` para que o limite ocioso não mascare o absoluto. Após rejeitar novas operações da sessão expirada/revogada, liberar o provider e provar persistência/continuidade do turno aceito.
- **Live email**: smoke separado com caixa de teste e segredo configurado no ambiente; comprovar entrega, confirmação e definição de senha sem registrar endereço, token ou URL. Se indisponível, deixar essa validação pendente.
- **A11y**: Playwright valida teclado, foco, labels e associação de erro/status; executar também inspeção manual com leitor de tela e registrar evidência separada.
- **Regression**: adaptar os testes existentes das features 001/002 para criar sessão em vez de enviar identidade demonstrativa. Arquivos afetados: `backend/tests/api/test_conversation_api.py`, `backend/tests/api/test_conversation_concurrency.py`, `backend/tests/api/test_conversation_history_api.py`, `backend/tests/api/test_missing_openrouter_key.py`, `backend/tests/api/test_provider_context_isolation.py`, `backend/tests/api/test_provider_failures.py`, `backend/tests/integration/test_conversation_lock.py`, `backend/tests/e2e/conftest.py` e `backend/tests/e2e/test_multi_process_concurrency.py`. Manter regressões de histórico, `409` na mesma conversa, progresso em conversas distintas, perda de sessão PostgreSQL, falhas/timeouts dos provedores e logs de latência.
- **Guided usability**: usar provider Fake, mailer test sink local e perfil limpo. Cadastro inclui abrir link capturado e definir senha; medir o fluxo completo. Avaliar login/logout conforme SC-009; registrar somente resultados reais.
- **Reprodutibilidade**: banco exclusivo `*_test`; Fake e transportes HTTP in-process. Nenhum teste de suite padrão precisa de rede externa, modelo, credencial real ou custo.
- **Live providers**: não enviar tráfego real no fluxo automatizado da feature 003. Além dos transportes determinísticos, executar smoke tests separados pela sessão autenticada para Ollama e OpenRouter, validando resposta, persistência, histórico, isolamento e redação de segredos. O smoke OpenRouter exige autorização explícita antes da chamada potencialmente cobrada. A evidência da feature 002 não substitui a validação pós-autenticação; indisponibilidade deixa somente o smoke correspondente pendente.

### Alternatives Considered

| Decision | Chosen | Alternative | Reason |
|---|---|---|---|
| Session validity | Opaque server-side session in PostgreSQL | Signed cookie or JWT with expiry only | A signed token remains usable after logout until expiry; revocation lists would add a second state mechanism. |
| Session storage | Existing PostgreSQL | Redis or third-party session store | The app already depends on PostgreSQL and MVP volume has no separate scaling requirement. |
| Password hash | `pwdlib` Argon2id | Plaintext/encryption, SHA-256, custom hash, full auth framework | Adaptive password hashing is required; this small boundary does not need a user-management framework. |
| Email ownership | Password chosen after link proof | Store a password on an unverified pending account | Mailbox ownership does not prove who chose a previously stored password; the latter enables account pre-hijacking. |
| Email delivery | SMTP adapter plus test fake | Provider-specific SDK, queue, test-only inbox endpoint | The requirement needs delivery; SMTP avoids a provider lock-in and the test fake avoids network/cost. |
| Rate limiting | PostgreSQL short-lived HMAC-keyed counters with atomic UPSERT | Process memory, Redis, permanent account lock | PostgreSQL works across app workers without a new service; memory is per-process and permanent lockout risks denial of service. |
| Session middleware | Narrow application session service and dependency | Starlette `SessionMiddleware` alone | Its signed cookie stores readable session data on the client and does not by itself provide server-side revocation needed by logout. |
| Data migration | Explicitly delete demo records and start empty | Guess account mappings or preserve demo identity as alternate auth | No demo identity proves a real person; user explicitly approved resetting those records. |
| CSRF defense | Session-bound synchronizer token plus origin validation for public state-changing requests | Rely on SameSite only | SameSite is defense in depth; cookie requests need request-bound protection. |

## Project Structure

### Documentation (this feature)

```text
specs/003-authentication-authorization/
├── plan.md
├── research.md
├── data-model.md
├── quickstart.md
├── contracts/
│   └── authentication-openapi.yaml
└── tasks.md                  # created by $speckit-tasks
```

### Source Code (repository root)

```text
backend/app/
├── config.py               # trusted proxy CIDRs and protected auth settings
├── application/
│   ├── authentication.py     # registration, login, logout, session use cases
│   ├── ports.py              # auth persistence ports plus existing chat ports
│   └── conversations.py      # existing, still provider-neutral
├── domain/
│   └── accounts.py           # account/email/password policy types and errors
├── infrastructure/
│   ├── models.py             # Account, AuthSession, Conversation FK
│   ├── auth_repository.py    # pending registration, account and session persistence
│   ├── auth_tokens.py        # token digests and opaque cookie helpers
│   ├── email_sender.py       # SMTP adapter and test fake
│   ├── rate_limiter.py       # PostgreSQL multi-process counters
│   ├── password_hashing.py   # pwdlib boundary
│   ├── repositories.py       # chat persistence with account owner
│   └── seed.py               # remove demo seeding from application startup
├── interfaces/
│   ├── api/
│   │   ├── auth_routes.py    # public auth and current-session operations
│   │   ├── dependencies.py   # server-validated account and Origin dependencies
│   │   ├── schemas.py        # auth request/response models
│   │   └── routes.py         # protected chat routes using authenticated account
│   └── web/static/
│       ├── login.html
│       ├── register.html
│       ├── verify-email.html # consume URL fragment and collect post-proof password
│       ├── app.js            # remove demo identity header and selector
│       └── styles.css
└── main.py                   # auth dependencies, route/page wiring; no demo seed
backend/alembic/versions/
└── 0002_real_authentication.py
backend/tests/
├── unit/test_authentication.py
├── integration/test_auth_sessions.py
├── integration/test_auth_registration.py
├── integration/test_authenticated_conversation_ownership.py
├── api/test_auth_api.py
├── api/test_auth_session_security.py
├── api/test_authenticated_conversation_api.py
├── e2e/test_auth_registration_login.py
├── e2e/test_session_expiry_logout.py
├── e2e/test_auth_accessibility.py
├── e2e/test_conversation_history.py
└── e2e/test_authenticated_chat.py
```

**Structure Decision**: usar o monólito modular existente e acrescentar um serviço de aplicação para autenticação e repositório de sessões. A autenticação termina na interface HTTP; o núcleo de conversas continua dependente apenas de IDs de proprietário, repositórios e porta de provedor existentes.

## Phase 1 Constitution Check (Post-Design)

| Principle | Result | Evidence after design |
|---|---|---|
| I. Spec-Driven Development | Pass | Verificação de e-mail antes da senha, resposta genérica, CSRF, limits, acessibilidade, reset e isolamento têm comportamentos definidos na spec. |
| II. Incremental Development | Pass | Sem Redis, JWT ou provedor de identidade; SMTP é isolado atrás de porta e existe fake local para testes. |
| III. Modular Architecture | Pass | Auth fica na fronteira; providers e domínio de conversa não recebem estado de sessão. |
| IV. AI Engineering | Pass | Modelo não decide identidade ou permissão; regras de acesso são determinísticas. |
| V. Quality and Testing | Pass | Cobertura separada de hashing, mailer fake, verificação, limits, API, E2E, migration e regressão determinística. |
| VI. Security and Reliability | Pass | Password só após prova do e-mail, sessões revogáveis, CSRF, limites multi-worker com proxy confiável explicitamente configurado e segredo HMAC protegido, ownership e logs redigidos. |
| VII. Observability | Pass | Categorias de auth correlacionáveis sem PII/segredos; latência/falhas de LLM mantidas. |
| VIII. Verifiable Learning | Pass | Quickstart permitirá repetir migration, testes e fluxo completo; pesquisa registra alternativas e limites. |

## Complexity Tracking

Não há violações constitucionais que exijam exceção.
