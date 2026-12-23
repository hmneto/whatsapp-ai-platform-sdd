# Data Model: Autenticação e autorização

## Entities

### Account

Representa uma pessoa autenticável e proprietária de conversas.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Identidade interna da conta | UUID, primary key; nunca aceito do cliente como prova de identidade |
| `email_normalized` | Identificador de login | Obrigatório e único após trim e lowercase; formato de e-mail válido |
| `password_hash` | Hash de verificação de senha | Obrigatório; Argon2id gerado por `pwdlib`; não contém senha reversível |
| `created_at` | Criação da conta | Obrigatório, UTC |

### AuthSession

Representa uma sessão web revogável vinculada a uma conta.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Chave interna da sessão | UUID, primary key; não enviado ao navegador como identificador de autenticação |
| `account_id` | Proprietário da sessão | Obrigatório; FK para `Account.id`, `ON DELETE CASCADE` |
| `token_digest` | Digest do token opaco transportado no cookie | Obrigatório e único; token original de alta entropia não é armazenado |
| `csrf_token_digest` | Digest do token CSRF da sessão | Obrigatório e não reutilizado como token de autenticação |
| `created_at` | Início da sessão | Obrigatório, UTC; início do limite absoluto de 12h |
| `last_activity_at` | Última solicitação autenticada | Obrigatório, UTC; define limite de 30 min sem atividade |

Uma sessão é válida quando o digest corresponde a uma linha e ambas as condições são verdadeiras: `now < created_at + 12h` e `now - last_activity_at < 30m`. Logout remove ou revoga a linha no mesmo commit antes de responder. Uma linha vencida nunca autoriza uma solicitação, mesmo se a limpeza física ocorrer depois.

### Conversation

Mantém a estrutura atual e a ordem do histórico; o proprietário passa a ser uma `Account`.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Identificador da conversa | UUID existente |
| `owner_id` | Conta proprietária | FK para `Account.id`, indexada; resolvida pelo servidor a partir da sessão |
| `created_at`, `updated_at` | Datas existentes | Mantidas |
| `next_sequence` | Próxima sequência de mensagem | Mantida |
| `turn_lock_key` | Chave de lock PostgreSQL | Mantida única, positiva e gerada pelo banco; não relacionada ao token de sessão |

### Message

Mensagem de usuário ou assistente associada a uma conversa; modelo e regras permanecem os da feature 001.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Identificador | UUID existente |
| `conversation_id` | Conversa proprietária | FK existente com cascade na remoção da conversa |
| `sequence_number` | Ordem dentro da conversa | Única por conversa |
| `role`, `content`, `created_at` | Conteúdo e origem | Restrições existentes mantidas |

## Relationships and Invariants

- `Account (1) -> (many) AuthSession`; sessão pertence a uma conta e é invalidada se a conta for removida.
- `Account (1) -> (many) Conversation`; autorização verifica `owner_id` de cada operação.
- `Conversation (1) -> (many) Message`; exclusão de conversa remove mensagens conforme regra existente.
- Identidade autenticada vem da sessão validada. IDs de conta, e-mail, `X-Demo-User-Id` ou `owner_id` enviados pelo cliente não podem conceder acesso.
- Senhas nunca são armazenadas em texto puro. Token de sessão e token CSRF originais não são persistidos nem logados; somente seus digests são armazenados.
- Para usuários com e-mail inexistente, a verificação de login usa hash fictício para nivelar o trabalho de hash e emitir erro genérico.
- Requests de chat validam sessão/autorização antes de adquirir o lock de turno. A dependência de auth não segura transação/conexão durante a geração do LLM.
- CSRF é uma credencial de requisição de mesma origem separada da sessão; mutações autenticadas a verificam. Login/cadastro validam a origem.

## Migration from the Demonstration Model

1. Excluir `conversations` (a FK atual remove mensagens em cascade) e em seguida usuários de `demo_users`.
2. Remover a FK/estrutura de `demo_users` e criar `accounts` e `auth_sessions`.
3. Apontar `conversations.owner_id` para `accounts.id` e preservar as restrições/chave `turn_lock_key` e a schema de `messages`.
4. Remover o seed demonstrativo do startup.

O conteúdo apagado não é recuperável pelo downgrade. O downgrade pode recriar tabelas legadas vazias, sem tentar inventar nomes ou propriedade de usuários demonstrativos.
