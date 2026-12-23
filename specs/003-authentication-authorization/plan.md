# Implementation Plan: Autenticação e autorização

**Branch**: `003-authentication-authorization` | **Date**: 2026-12-22 | **Spec**: [spec.md](./spec.md)

## Summary

Substituir a seleção de identidade demonstrativa por contas de e-mail e senha, sessões de navegador protegidas e autorização de recursos derivada exclusivamente da sessão validada pelo servidor. O MVP usará sessões opacas com estado no PostgreSQL para atender logout imediato, 30 minutos de inatividade e limite absoluto de 12 horas. Uma migration aprovada remove os dados demonstrativos antes da ativação e troca a propriedade das conversas para contas reais. O chat e os adaptadores de IA continuam independentes da autenticação.

## Technical Context

**Language/Version**: Python 3.12

**Primary Dependencies**: FastAPI, Pydantic, SQLAlchemy 2, Alembic, PostgreSQL e `pwdlib[argon2]` para hash adaptativo de senhas. `pwdlib` é a única dependência funcional nova prevista.

**Storage**: PostgreSQL existente, com tabelas para contas e sessões; conversas passam a apontar para contas. Nenhum serviço externo de sessão será introduzido.

**Testing**: Pytest para regras, APIs e banco; Playwright para fluxos de navegador; PostgreSQL isolado de teste para migrations e concorrência.

**Target Platform**: Aplicação web/API existente em Docker Compose local e serviço Linux.

**Project Type**: Monólito modular com interface web estática, API, aplicação, domínio e infraestrutura.

**Performance Goals**: Não foi definido um SLO de autenticação. O limite de 30 segundos de chamadas ao LLM e as medições de latência existentes permanecem inalterados.

**Constraints**: Cookie de sessão somente de transporte, protegido com `HttpOnly`, `Secure` em HTTPS, `SameSite=Lax`, `Path=/` e sem atributo `Domain`; estado e revogação validados no servidor. As sessões expiram após 30 minutos sem atividade ou 12 horas absolutas. Dados demonstrativos existentes são removidos pela migration autorizada. Testes não acessam provedores pagos.

**Scale/Scope**: MVP para o chat atual; sem alvo de usuários simultâneos, papéis, autenticação social, recuperação de senha, MFA ou serviço de e-mail.

## Constitution Check

*Gate: reviewed before Phase 0 research and again after Phase 1 design.*

| Principle | Gate result | Plan evidence |
|---|---|---|
| I. Spec-Driven Development | Pass | Cadastro, sessão, isolamento, reset de dados legados e preservação do chat têm requisitos e cenários verificáveis. |
| II. Incremental Development | Pass | Reutiliza PostgreSQL, FastAPI e as camadas existentes; adiciona somente hash de senha e tabelas de conta/sessão necessárias. |
| III. Modular Architecture | Pass | A fronteira HTTP valida sessão e resolve a conta; `ConversationService` recebe somente o UUID proprietário e continua sem depender de cookies. |
| IV. AI Engineering | Pass | Autenticação não delega autorização a LLMs; os resultados dos provedores permanecem validados pelo fluxo atual. |
| V. Quality and Testing | Pass | Testes de regras, migrations, APIs, browser E2E e regressões das features 001/002 usam banco e provedores determinísticos. |
| VI. Security and Reliability | Pass | Senhas têm hash Argon2id, sessão é revogável no servidor, autorização é por propriedade, CSRF é considerado e segredos não entram em logs. |
| VII. Observability | Pass | Eventos de autenticação registram resultado e categoria sem e-mail, senha, token ou cookie; eventos existentes de provedor e latência permanecem. |
| VIII. Verifiable Learning | Pass | Research, modelo, contrato e quickstart registram decisões, alternativas, riscos e validação reproduzível. |

**Gate note**: a exclusão de dados demonstrativos é destrutiva e foi aprovada explicitamente na clarificação de `spec.md`. O downgrade poderá recriar a estrutura demonstrativa, mas não restaurará conversas apagadas; isso será documentado antes de execução.

## Phase 0: Research

As decisões e alternativas estão registradas em [research.md](./research.md). A pesquisa resolveu escolha do hash de senha, transporte e armazenamento de sessão, revogação, expiração, CSRF e limpeza dos dados demonstrativos.

## Phase 1: Design and Contracts

### Architecture

1. **Conta e senha**: normalizar e-mail antes de persistir; impor unicidade no PostgreSQL. Armazenar somente hash Argon2id produzido por `pwdlib`. Para e-mail inexistente, verificar um hash fictício com custo equivalente antes de responder à tentativa de login, reduzindo diferença temporal de enumeração.
2. **Sessão web**: criar token aleatório opaco de alta entropia, enviar uma única vez em cookie `HttpOnly`, `Secure` em HTTPS, `SameSite=Lax`, `Path=/`, sem `Domain`, e persistir somente o digest do token. O corpo de resposta, HTML e logs não contêm o token. O cookie é o meio de transporte aprovado pelo usuário.
3. **Estado, expiração e logout**: manter `account_id`, criação e última atividade em uma tabela PostgreSQL. Cada solicitação privada valida o digest e os dois prazos no servidor. Atualizar atividade em transação curta; invalidar a linha no logout e limpar o cookie. Uma sessão expirada é recusada mesmo que o navegador continue enviando o cookie. Não usar JWT, cache ou lista de bloqueio.
4. **CSRF**: cookies são enviados automaticamente pelo navegador; proteger operações mutáveis com token sincronizador associado à sessão, validado em cabeçalho de mesma origem. Cadastro e login sem sessão validam a origem da solicitação. `SameSite=Lax` é defesa adicional, não substitui a verificação de CSRF.
5. **Autorização**: uma dependência HTTP resolve a conta da sessão antes de entrar no serviço. Ela passa `account_id` às operações existentes. Rotas privadas sem sessão retornam `401`; páginas privadas redirecionam para login; recursos de terceiros continuam indistinguíveis de recursos inexistentes (`404`). Identificadores fornecidos pelo cliente não são usados como identidade.
6. **Chat e provedores**: a camada de conversação continua recebendo UUID do proprietário e não conhece cookies. Validação da sessão termina antes da chamada ao LLM e não mantém conexão de autenticação ou transação aberta durante essa chamada. Logout invalida solicitações futuras; um turno já aceito continua sujeito às garantias de concorrência e falha existentes.
7. **Remoção demonstrativa e reset**: a migration remove mensagens/conversas demonstrativas antes dos usuários, troca a referência de proprietário de `demo_users` para `accounts`, cria sessões e contas, e não copia identidades. Remover `GET /api/demo-users`, o header `X-Demo-User-Id`, seletores, seed e handlers, serviços, repositórios e modelos usados exclusivamente para a identidade demonstrativa. Preservar componentes compartilhados pelo chat, histórico e provedores.

### Migration and Data Reset

- A migration é executada sobre a revisão atual do Alembic e mantém o histórico de versões do schema.
- A ordem de remoção respeita as FKs atuais: excluir conversas (as mensagens são removidas pelo cascade), depois identidades demonstrativas. Não apagar o volume PostgreSQL inteiro nem recriar o banco como parte da migration.
- Criar `accounts` e `auth_sessions`, remover `demo_users` e redirecionar `conversations.owner_id` para `accounts.id`; `turn_lock_key` e sua unicidade permanecem intactos.
- `seed_demo_users()` deixa de executar no lifespan. Após upgrade, o banco não contém contas, conversas ou mensagens demonstrativas; o primeiro cadastro cria a primeira conta.
- A migration é irreversível quanto ao conteúdo apagado. `downgrade` pode reconstruir somente o schema legado vazio; não promete recuperar dados removidos.
- Testar a migration a partir de uma cópia isolada do schema anterior com demo users, conversas e mensagens, confirmando a remoção e a nova FK. Nunca usar o banco de produção para esse teste.

### API and Browser Decisions

- `POST /api/auth/register`: normaliza e-mail, aplica senha mínima de 12 caracteres, cria conta e estabelece sessão; resposta pública contém apenas dados de conta não secretos.
- `POST /api/auth/login`: credenciais válidas criam nova sessão; credenciais inválidas produzem resposta genérica sem distinção de conta inexistente/senha incorreta.
- `GET /api/auth/me`: retorna identidade pública da sessão e o token CSRF, sem retornar o identificador da sessão.
- `POST /api/auth/logout`: requer sessão válida e CSRF, revoga a sessão corrente no banco e expira o cookie. Depois da primeira resposta, o mesmo cookie recebe `401`.
- Não existe `GET /api/demo-users` nem rota compatível com `X-Demo-User-Id`; remover seletores e chamadas demonstrativas e seus componentes exclusivos. Preservar componentes compartilhados de chat, histórico e provedores.
- As operações privadas do chat permanecem limitadas a listar/criar conversas, consultar histórico e enviar mensagens. Não acrescentar operações de alteração ou exclusão.
- A interface oferece páginas públicas de cadastro/login e uma ação visível de logout. A página do chat exige sessão.
- Requisições mutáveis autenticadas exigem token CSRF. Requests sem sessão recebem `401`; navegação de página privada sem sessão redireciona para login.

Detalhes de schema e contratos estão em [data-model.md](./data-model.md) e [contracts/authentication-openapi.yaml](./contracts/authentication-openapi.yaml).

### Testing Strategy

- **Unit**: normalização de e-mail, política mínima de senha, hash/verify Argon2id, hash do token de sessão, prazos idle/absolute e mapeamento de falhas genérico.
- **Integration/PostgreSQL**: e-mail único sob tentativas concorrentes, criação/revogação de sessão, logout, expiração nos limites, atualização de atividade, troca de FK, remoção ordenada dos dados demo e preservação de `turn_lock_key`.
- **API**: cadastro/login/logout e cookie; credenciais inválidas genéricas; ausência/replay/expiração de sessão; token CSRF; `401` privado; isolamento e `404` de recurso de outro usuário; rejeição da identidade demonstrativa e não exposição de senha/token/cookie em JSON/logs.
- **E2E/browser**: cadastro, login, recarga da página, uso de conversa com Fake, logout, redirecionamento à tela de login e tentativa de reutilizar sessão encerrada.
- **Regression**: adaptar os testes existentes das features 001/002 para criar sessão em vez de enviar identidade demonstrativa. Arquivos afetados: `backend/tests/api/test_conversation_api.py`, `backend/tests/api/test_conversation_concurrency.py`, `backend/tests/api/test_conversation_history_api.py`, `backend/tests/api/test_missing_openrouter_key.py`, `backend/tests/api/test_provider_context_isolation.py`, `backend/tests/api/test_provider_failures.py`, `backend/tests/integration/test_conversation_lock.py`, `backend/tests/e2e/conftest.py` e `backend/tests/e2e/test_multi_process_concurrency.py`. Manter regressões de histórico, `409` na mesma conversa, progresso em conversas distintas, perda de sessão PostgreSQL, falhas/timeouts dos provedores e logs de latência.
- **Guided usability**: com provedor Fake e perfil limpo, avaliar cadastro, login e logout em sessões guiadas. O moderador lê somente o enunciado; registrar duração e assistência por fluxo. Aprovar cada sessão somente se os três fluxos forem concluídos sem assistência e cada um durar até 2 minutos. Não inferir percentual populacional nem registrar resultados antes da execução.
- **Reprodutibilidade**: banco exclusivo `*_test`; Fake e transportes HTTP in-process. Nenhum teste de suite padrão precisa de rede externa, modelo, credencial real ou custo.
- **Live providers**: não enviar tráfego pago no fluxo automatizado da feature 003. A validação de auth em E2E usa Fake; os contratos existentes de Ollama/OpenRouter permanecem cobertos por transportes determinísticos.

### Alternatives Considered

| Decision | Chosen | Alternative | Reason |
|---|---|---|---|
| Session validity | Opaque server-side session in PostgreSQL | Signed cookie or JWT with expiry only | A signed token remains usable after logout until expiry; revocation lists would add a second state mechanism. |
| Session storage | Existing PostgreSQL | Redis or third-party session store | The app already depends on PostgreSQL and MVP volume has no separate scaling requirement. |
| Password hash | `pwdlib` Argon2id | Plaintext/encryption, SHA-256, custom hash, full auth framework | Adaptive password hashing is required; this small boundary does not need a user-management framework. |
| Session middleware | Narrow application session service and dependency | Starlette `SessionMiddleware` alone | Its signed cookie stores readable session data on the client and does not by itself provide server-side revocation needed by logout. |
| Data migration | Explicitly delete demo records and start empty | Guess account mappings or preserve demo identity as alternate auth | No demo identity proves a real person; user explicitly approved resetting those records. |
| CSRF defense | Session-bound synchronizer token plus origin check for login/register | Rely on SameSite only | SameSite is defense in depth; authenticated cookie requests need a request-bound CSRF check. |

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
├── application/
│   ├── authentication.py     # registration, login, logout, session use cases
│   ├── ports.py              # auth persistence ports plus existing chat ports
│   └── conversations.py      # existing, still provider-neutral
├── domain/
│   └── accounts.py           # account/email/password policy types and errors
├── infrastructure/
│   ├── models.py             # Account, AuthSession, Conversation FK
│   ├── auth_repository.py    # account and server-side session persistence
│   ├── password_hashing.py   # pwdlib boundary
│   ├── repositories.py       # chat persistence with account owner
│   └── seed.py               # remove demo seeding from application startup
├── interfaces/
│   ├── api/
│   │   ├── auth_routes.py    # public auth and current-session operations
│   │   └── routes.py         # protected chat routes using authenticated account
│   └── web/static/
│       ├── login.html
│       ├── register.html
│       ├── app.js            # remove demo identity header and selector
│       └── styles.css
└── main.py                   # auth dependencies, route/page wiring; no demo seed
backend/alembic/versions/
└── 0002_real_authentication.py
backend/tests/
├── unit/test_authentication.py
├── integration/test_auth_sessions.py
├── api/test_auth_api.py
├── e2e/test_auth_flow.py
└── e2e/test_authenticated_chat.py
```

**Structure Decision**: usar o monólito modular existente e acrescentar um serviço de aplicação para autenticação e repositório de sessões. A autenticação termina na interface HTTP; o núcleo de conversas continua dependente apenas de IDs de proprietário, repositórios e porta de provedor existentes.

## Phase 1 Constitution Check (Post-Design)

| Principle | Result | Evidence after design |
|---|---|---|
| I. Spec-Driven Development | Pass | Cookie de sessão, expiração, reset de dados e isolamento têm comportamentos definidos em spec e contrato. |
| II. Incremental Development | Pass | Sem Redis, JWT, provedor externo de identidade ou serviço de e-mail; só uma nova dependência de hash. |
| III. Modular Architecture | Pass | Auth fica na fronteira; providers e domínio de conversa não recebem estado de sessão. |
| IV. AI Engineering | Pass | Modelo não decide identidade ou permissão; regras de acesso são determinísticas. |
| V. Quality and Testing | Pass | Cobertura separada unitária, integração, API, E2E, migração e regressão determinística. |
| VI. Security and Reliability | Pass | Hash adaptativo, estado revogável, CSRF, ownership server-side, cookie protegido e logs redigidos. |
| VII. Observability | Pass | Eventos de auth não incluem PII/segredos; latência/falhas de LLM existentes mantidas. |
| VIII. Verifiable Learning | Pass | Quickstart permitirá repetir migration, testes e fluxo completo; pesquisa registra alternativas e limites. |

## Complexity Tracking

Não há violações constitucionais que exijam exceção.
