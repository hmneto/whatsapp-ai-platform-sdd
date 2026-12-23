# Data Model: Autenticação e autorização

## Entities

### PendingRegistration

Representa uma solicitação temporária de cadastro antes de existir uma conta. Não contém senha nem concede acesso.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Identificador interno | UUID, primary key |
| `email_normalized` | Endereço alvo | Obrigatório, único enquanto pendente; usado para envio e não escrito em logs |
| `token_digest` | Digest do segredo enviado no link | Obrigatório e único; token em claro nunca persistido |
| `created_at` | Momento de solicitação | Obrigatório, UTC |
| `expires_at` | Prazo do link | Obrigatório, UTC; prazo de 24h é decisão inicial do plano |
| `last_sent_at` | Último envio | Obrigatório, UTC; usado no limite de reenvio |

Não existe `password_hash` nem FK para Account. Uma conta existente não gera novo cadastro pendente. Um reenvio substitui o digest e validade, invalidando imediatamente links anteriores. Um registro vencido pode ser substituído por nova solicitação dentro dos limites.

### Account

Representa uma pessoa que confirmou posse do e-mail e definiu sua senha.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Identidade interna | UUID, primary key; nunca aceito do cliente como prova de identidade |
| `email_normalized` | Identificador de login | Obrigatório, único após trim/lowercase segundo regra da spec |
| `password_hash` | Verificador da senha | Obrigatório; Argon2id por `pwdlib`; criado somente após consumir link válido |
| `email_verified_at` | Prova de posse | Obrigatório, UTC; account não existe antes da confirmação |
| `created_at` | Criação da conta | Obrigatório, UTC; ocorre com confirmação e definição de senha |

### AuthSession

Representa uma sessão web revogável vinculada a uma conta verificada.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Chave interna | UUID, primary key; não enviado como segredo de autenticação |
| `account_id` | Proprietário | Obrigatório; FK para Account.id, `ON DELETE CASCADE` |
| `token_digest` | Digest do cookie opaco | Obrigatório e único; token original não armazenado |
| `csrf_token_digest` | Digest do token CSRF | Obrigatório e distinto do digest de sessão |
| `created_at` | Início da sessão | UTC; início do limite absoluto de 12h |
| `last_activity_at` | Última solicitação válida | UTC; define limite ocioso de 30min |

Sessão válida quando o digest corresponde a uma linha, `now < created_at + 12h` e `now - last_activity_at < 30m`. Logout revoga a linha antes de responder. A conta pode ter múltiplas sessões independentes; logout revoga apenas uma.

### AuthRateLimitWindow

Mantém contadores temporários para rate limiting entre processos da aplicação.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Identificador | UUID, primary key |
| `operation` | cadastro, login ou reenvio | Enumeração fechada; separado por operação |
| `scope` | email ou source_network | Define chave do limite |
| `key_digest` | HMAC-SHA-256 do e-mail normalizado ou rede de origem canonicalizada | Obrigatório; não contém e-mail/IP em claro; não registrado em logs |
| `window_started_at` | Início da janela | UTC |
| `attempt_count` | Total de tentativas | Inteiro não negativo, atualizado atomicamente |
| `blocked_until` | Fim de bloqueio temporário | UTC nullable; nunca bloqueio permanente |
| `expires_at` | Limpeza lógica/física | UTC; após o limite do maior período configurado |

Unique index em `(operation, scope, key_digest)`. Mutação atômica via PostgreSQL UPSERT. Para `source_network`, IPv4 é representado por `/32` e IPv6 agrupado por `/64`; IPv4-mapped IPv6 é convertido para IPv4 antes do agrupamento. Sem proxy explicitamente confiável, usar o peer do socket e ignorar `X-Forwarded-For`. Usar exclusivamente `X-Forwarded-For` quando o peer imediato corresponder a `TRUSTED_PROXY_CIDRS`; ignorar `Forwarded` mesmo quando estiver presente ou conflitar. Proxies confiáveis devem remover o header do cliente e construir a cadeia com peers observados. Percorrer a cadeia da direita para a esquerda até a primeira origem não confiável. Cabeçalho ausente, duplicado ou malformado resulta no peer direto como chave, nunca num endereço arbitrário do cliente. Endereços IP/e-mails em claro não são armazenados nesta tabela.

`AUTH_RATE_LIMIT_HMAC_KEY` é um segredo dedicado de pelo menos 32 bytes aleatórios de CSPRNG, obrigatório em produção, sem default e fornecido por secret store/ambiente protegido. O HMAC inclui prefixo de domínio, versão, operação, escopo e valor canonicalizado; não reutilizar a chave para sessão ou CSRF. Todos os workers devem usar a mesma versão. Rotação muda os digests e reinicia buckets ativos; coordenar a mudança em todos os workers para não dividir contadores entre versões, tratando-a como operação que altera temporariamente a janela de bloqueio, sem fallback a uma chave padrão.

IPv6 `/64` pode agrupar clientes legítimos do mesmo prefixo delegado; NAT IPv4 também pode agrupar várias pessoas. O limite separado por e-mail reduz, mas não elimina, esses falsos positivos. O tamanho dos prefixos é decisão do MVP e deve ser reavaliado com métricas sem armazenar endereços em claro.

### Conversation

Mantém estrutura e ordem atuais; proprietário passa a ser Account.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Identificador | UUID existente |
| `owner_id` | Proprietário | FK/index para Account.id; derivado da sessão no servidor |
| `created_at`, `updated_at` | Datas | Mantidas |
| `next_sequence` | Próxima sequência | Mantida |
| `turn_lock_key` | Chave advisory lock | Única, positiva, gerada pelo banco |

### Message

Mensagem ordenada de usuário/assistente em uma conversa; regras da feature 001 permanecem.

| Field | Meaning | Invariant |
|---|---|---|
| `id` | Identificador | UUID existente |
| `conversation_id` | Conversa | FK existente com cascade |
| `sequence_number` | Ordem | Única por conversa |
| `role`, `content`, `created_at` | Conteúdo/origem | Restrições existentes mantidas |

## Relationships and Invariants

- Account (1) -> (many) AuthSession; sessão só pode pertencer a conta verificada.
- Account (1) -> (many) Conversation; autorização consulta owner_id em cada operação.
- Conversation (1) -> (many) Message; persistência e ordem existentes preservadas.
- PendingRegistration não possui senha, sessão ou recurso de chat.
- Conta só é criada na transação que consome o digest de verificação válido e grava o hash da senha escolhida após abrir o link.
- IDs de conta, e-mail, `X-Demo-User-Id` ou owner_id fornecidos pelo cliente não concedem acesso.
- Senhas são Argon2id; tokens de e-mail, sessão e CSRF só persistem como digests. Nenhum token, e-mail, IP ou conteúdo de mensagem entra nos logs.
- Login para e-mail inexistente, cadastro já existente, link não elegível e conta ainda não existente usa resposta pública genérica; limites também são aplicados sem revelar existência.
- Requests de chat validam a sessão antes do lock do turno. Nenhuma transação/connection de auth fica aberta durante a chamada LLM.
- Logout e create conversation serializam pela sessão: se logout commit primeiro, criação falha sem persistir; se create commit primeiro, recurso permanece da conta. UI descarta resposta de leitura tardia.

## Email Verification Lifecycle

1. `POST /api/auth/register` cria ou renova PendingRegistration sem senha e sempre retorna corpo/status genérico.
2. Um token de 256 bits de CSPRNG é enviado no fragmento de URL da página de verificação; o banco guarda SHA-256 digest. Fragmento não é enviado no request HTTP inicial.
3. A página remove token da barra/histórico antes de renderizar e envia token+senha ao POST verify. Não carregar scripts de terceiros; usar `Cache-Control: no-store` e `Referrer-Policy: no-referrer`.
4. Em transação curta, localizar/lockar PendingRegistration por digest, validar expiry e unused, inserir Account com email único e Argon2id hash, consumir/remover pending. Não emitir sessão até login separado.
5. Reenvio rate-limited invalida o token antigo antes de gravar novo digest e validade. Link inválido/expirado/usado tem resposta genérica e não cria conta.
6. Falha de envio não deve produzir resposta que revele existência; registrar evento categorizado sem e-mail ou token. Pessoa pode pedir reenvio após intervalo.

## Migration from the Demonstration Model

1. Remover conversations (messages em cascade) e demo users, em transação da migration.
2. Criar accounts, pending registrations, auth sessions e rate limit state; trocar FK de conversations.owner_id para accounts.id.
3. Preservar messages schema, sequence constraints e turn_lock_key. Remover demo seed no startup.
4. Upgrade é irreversível quanto ao conteúdo apagado. Downgrade pode recriar apenas schema legado vazio.
5. Exercitar migration, rollback/falha e repetição em cópia isolada do schema anterior, com guard que valida host e database terminando em `_test`. Não testar destruição no banco da aplicação.
6. Antes de aplicar no banco da aplicação, fazer preflight manual do alvo, backup, verificação do arquivo e restauração ensaiada em banco descartável. Exigir autorização explícita para aquele host/database. Backups não são versionados e têm acesso/retenção restritos.
