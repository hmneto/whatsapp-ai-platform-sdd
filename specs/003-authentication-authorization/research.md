# Research: Autenticação e autorização

## Email verification and account pre-hijacking

- **Decision**: cadastro recebe somente e-mail. A pessoa abre um link temporário de uso único e escolhe sua senha depois da prova de posse; só então criar Account. PendingRegistration nunca contém senha. Link expira em 24h; reenvio invalida o anterior.
- **Rationale**: confirmar controle da caixa postal não prova quem escolheu uma senha guardada antes. A OWASP descreve pre-account hijacking se um atacante guardar senha no cadastro e a vítima posteriormente confirmar o e-mail. A senha pós-link elimina esse caminho no fluxo escolhido.
- **Alternatives considered**: armazenar senha enquanto account está pendente (rejeitado pelo risco de takeover); pedir nova senha depois de confirmação (equivalente em segurança, mas mantém coleta e descarte desnecessários da primeira).
- **Token handling**: CSPRNG 256 bits, armazenar somente SHA-256 digest; comparar digest e consumir em transação. Link usa fragmento URL, que não é enviado na requisição GET inicial; a página o remove de imediato, faz POST same-origin e não carrega scripts externos. Reenvio substitui o token; token inválido/expirado/usado não cria conta.
- **Alternatives**: token na query ou path transmite segredo em requests/logs/referrer; código de e-mail exigiria UI de digitação e proteção contra força bruta. Link temporário foi escolha aprovada.
- **Sources**: [OWASP Email Validation and Verification Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Email_Validation_and_Verification_Cheat_Sheet.html) recomenda token criptograficamente aleatório, single-use, time-limited, não ativar antes de verificar e alerta que mailbox proof não prova quem escolheu senha pre-stored. [OWASP WSTG Email Address Verification](https://owasp.org/www-project-web-security-testing-guide/latest/07-Identity_Management/05-Email_Address_Verification/) orienta testar expiração, replay e links anteriores.
- **Limitations**: verificação de e-mail prova acesso à caixa postal no momento, não identidade civil nem fator forte. O recurso não inclui MFA nem recuperação de senha.

## Email delivery

- **Decision**: porta `EmailSender` na aplicação, adaptador SMTP configurado por ambiente para execução real e fake em testes. SMTP usa TLS; endereço de remetente e credenciais são configuração operacional protegida. Falha de entrega mantém resposta genérica, registra somente categoria/correlação e permite nova tentativa após cooldown.
- **Rationale**: uma confirmação enviada exige entrega, mas não exige SDK de fornecedor, fila ou broker. A biblioteca padrão Python evita nova dependência funcional; a interface deixa um futuro fornecedor substituível.
- **Alternatives considered**: SDK de provedor específico (lock-in e custo/configuração); fila/transactional outbox (mais componentes e operação); expor link em endpoint de debug (revela token e amplia superfície). O fake não fica acessível por uma rota de produção.
- **Testing**: fake outbox em memória injetado por fixture expõe link somente ao teste E2E. Suite padrão não acessa rede, credenciais ou serviço de e-mail.

## Rate limiting

- **Decision**: estado em PostgreSQL compartilhado entre workers, chaves de operação + HMAC de e-mail normalizado e de IP de origem confiável. UPSERT atômico incrementa janela; registros expiram e não armazenam e-mail/IP em claro. Aplicar em login, cadastro e reenvio.
- **Initial MVP values**: login 5 falhas por e-mail em 15min e cooldown de 15min; agregado de 30 tentativas por IP em 15min. Cadastro/reenvio: intervalo mínimo de 5min e no máximo 5 mensagens por e-mail/hora; agregado de 20 requests/IP/hora. Sem bloqueio permanente. São parâmetros iniciais do plano, não valores prescritos por padrão externo.
- **Rationale**: PostgreSQL já existe e permite coordenação multiprocesso sem Redis. HMAC reduz exposição do material de chave armazenado; janelas temporárias limitam retenção. Limites simultâneos por endereço e rede cobrem ataques de uma origem e distribuídos, com risco de falso positivo em IP compartilhado.
- **Alternatives considered**: contador em memória (inconsistente entre processos/restarts); Redis (nova tecnologia/runtime); bloquear permanentemente conta (nega serviço a usuários legítimos). Valores devem ser recalibrados a partir de observação real.
- **Responses and privacy**: registro/reenvio usam o mesmo 202 e corpo para endereço novo, pendente ou já associado. Bloqueio usa 429 genérico e Retry-After da janela, sem indicar existência da conta. Não logar e-mail, IP ou HMAC.
- **Source**: [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html) recomenda mensagens genéricas e throttling, mas alerta para lockout usado como denial of service; não define thresholds universais. [PostgreSQL INSERT documentation](https://www.postgresql.org/docs/17/sql-insert.html) documenta que ON CONFLICT DO UPDATE garante resultado atômico insert/update sob concorrência.

## Password storage, session, and CSRF

- **Password decision**: `pwdlib[argon2]` Argon2id; normalização definida pela spec e unique index. Login inexistente/não verificado/inválido tem corpo/status genérico e execução de hash fictício para reduzir diferenças de tempo.
- **Session decision**: token opaco, cookie HttpOnly, Secure em HTTPS, SameSite=Lax, Path=/, host-only; persistir digest no PostgreSQL. Logout revoga a sessão atual. Idle 30m e absolute 12h avaliados no servidor; account pode ter várias sessões.
- **CSRF decision**: token sincronizador ligado à sessão em mutações autenticadas; validar Origin nos endpoints públicos de estado. SameSite é defesa adicional.
- **Sources**: [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [OWASP Authentication Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Authentication_Cheat_Sheet.html), [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [FastAPI password hashing](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/).

## Existing modular application and ownership

- **Decision**: HTTP boundary validates session and supplies account UUID. `ConversationService` and provider adapters remain cookie/session unaware. Logout/create race serializes through the auth-session row; LLM turn already accepted follows the existing provider/turn pipeline without keeping auth transaction open.
- **Rationale**: current conversation service already receives owner UUID explicitly. This avoids coupling domain/chat to web sessions and preserves feature 001/002 lock semantics.
- **Source**: local inspection of `backend/app/interfaces/api/routes.py`, `backend/app/application/conversations.py`, and `backend/app/infrastructure/models.py`.

## Destructive migration and operations

- **Decision**: use existing Alembic/PostgreSQL; delete demo conversations (messages cascade) and users, replace owner FK, add auth tables, remove demo seed. Test migration and injected rollback/retry only on a dedicated `*_test` copy.
- **Operational gate**: before applying to the application database, verify host/database/user, make a restricted backup, validate the backup file, restore it into a disposable database and verify schema/row evidence, then obtain explicit approval for that exact target. A prior product decision to reset data is not approval for a particular run.
- **Rationale**: deleted demo conversations cannot be restored by schema downgrade. The migration should run in one PostgreSQL transaction. Failures must leave schema/data/version consistent; after rollback and correction, Alembic upgrade can be retried safely.
- **Alternatives considered**: testing in the application database (unsafe); dropping the whole volume (unnecessary and destructive); infer or preserve demo identity (no real ownership proof).
- **Limitations**: backup/restore procedure is documented, not performed. Do not report a restore as validated until an actual disposable restore is observed.

## Observability preservation

- **Decision**: retain provider event and latency measurements; add categorized auth registration/login/verification/session/rate-limit/CSRF events using random request correlation ID. Exclude email, IP, account/session identifiers, passwords, all tokens, provider credentials and message contents.
- **Rationale**: diagnose security and delivery failures while minimizing stored personal data. Correlation only links one request's relevant logs; it is not an account identifier.
- **Testing**: inspect captured logs for every event category and assert forbidden values are absent; provider latency/failure regression stays covered.

## Summary of research decisions

All behavior choices needed for this plan are in `spec.md`. Plan-specific initial thresholds, 24h verification lifetime, SMTP adapter, fake mailer, PostgreSQL counters and migration safeguards are recorded above as design decisions with limitations. No production implementation or migration has run.
