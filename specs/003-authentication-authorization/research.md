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

- **Decision**: porta `EmailSender` na aplicação, adaptador SMTP configurado por ambiente para execução real e fake em testes. SMTP usa TLS; endereço de remetente e credenciais são configuração operacional protegida. Falha de entrega mantém resposta genérica, registra somente categoria/correlação e permite nova tentativa após cooldown. Um smoke test manual separado deve comprovar entrega real e confirmação usando uma caixa de teste; sem disponibilidade SMTP, essa evidência fica pendente.
- **Rationale**: uma confirmação enviada exige entrega, mas não exige SDK de fornecedor, fila ou broker. A biblioteca padrão Python evita nova dependência funcional; a interface deixa um futuro fornecedor substituível.
- **Alternatives considered**: SDK de provedor específico (lock-in e custo/configuração); fila/transactional outbox (mais componentes e operação); expor link em endpoint de debug (revela token e amplia superfície). O fake não fica acessível por uma rota de produção.
- **Testing**: fake outbox em memória injetado por fixture expõe link somente ao teste E2E. Suite padrão não acessa rede, credenciais ou serviço de e-mail.
- **Live validation**: verificar recebimento, abertura do link e definição de senha sem registrar o endereço de teste, token ou URL completa. Não faz parte da suite determinística.

## Rate limiting

- **Decision**: estado em PostgreSQL compartilhado entre workers. Por padrão usar peer do socket e ignorar `X-Forwarded-For`. Só aceitar `X-Forwarded-For` se o peer imediato pertencer a `TRUSTED_PROXY_CIDRS`; `Forwarded` é sempre ignorado, inclusive em caso de conflito. Proxy confiável remove o header encaminhado pelo cliente e constrói a cadeia a partir dos peers observados. Percorrer a cadeia da direita para a esquerda até a primeira origem não confiável. Cabeçalho ausente, duplicado ou malformado resulta no peer como fallback. Nunca confiar diretamente em valor enviado por cliente. Canonicalizar IPv4 como rede `/32` e agrupar IPv6 em `/64`; normalizar IPv4-mapped IPv6 para IPv4 antes da classificação. Calcular HMAC-SHA-256 de e-mail normalizado ou prefixo de rede, separado por operação e escopo, sobre `whatsapp-ai-platform:auth-rate-limit:v1:<operation>:<scope>:<canonical-value>`. PostgreSQL guarda digest e contador, nunca endereço em claro.
- **HMAC key protection**: `AUTH_RATE_LIMIT_HMAC_KEY` contém ao menos 32 bytes aleatórios de CSPRNG, é obrigatória em produção e não tem default. Injetar por secret store/ambiente protegido, restringir leitura ao processo API e nunca expor em logs, respostas, argumentos de processo ou arquivos versionados. Não reutilizar para sessão ou CSRF. Rotação troca os digests e reinicia os buckets ativos; planejar como mudança operacional consciente, sem fallback para chave padrão.
- **Initial MVP values**: login 5 falhas por e-mail em 15min e cooldown de 15min; agregado de 30 tentativas por rede canonicalizada em 15min. Cadastro/reenvio: intervalo mínimo de 5min e no máximo 5 mensagens por e-mail/hora; agregado de 20 requests por rede/hora. Sem bloqueio permanente. São parâmetros iniciais do plano, não valores prescritos por padrão externo.
- **Rationale**: PostgreSQL já existe e permite coordenação multiprocesso sem Redis. IPv4 `/32` limita por endereço; IPv6 `/64` dificulta contorno por rotação de interface dentro do prefixo. A regra pode agrupar pessoas em NATs, redes compartilhadas e prefixos IPv6 delegados; o limite por e-mail continua independente. HMAC limita exposição caso a tabela seja lida, mas sua chave permanece segredo crítico do processo.
- **Alternatives considered**: contador em memória (inconsistente entre processos/restarts); Redis (nova tecnologia/runtime); bloquear permanentemente conta (nega serviço a usuários legítimos); IPv6 `/128` (mais fácil de contornar por rotação); confiar sempre em forwarded headers (falsificável por clientes). Valores e agrupamento devem ser avaliados com observação real; alterar o prefixo é mudança de política, não ajuste invisível.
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

## Authenticated real-provider regression

- **Decision**: smoke tests reais pós-autenticação, separados da suite padrão, validam Ollama e OpenRouter através de sessão de conta; cada um cobre resposta não vazia, persistência, histórico, isolamento entre contas e ausência de credenciais em interface/resposta/log.
- **Authorization**: nenhum teste pago automatizado. Exigir autorização explícita antes de qualquer smoke OpenRouter. Indisponibilidade mantém pendente só o smoke correspondente.
- **Evidence**: atualizar `quickstart.md` com estado e observação real; resultados da feature 002, executados antes da autenticação, não comprovam esta validação.

## Summary of research decisions

All behavior choices needed for this plan are in `spec.md`. Plan-specific initial thresholds, 24h verification lifetime, SMTP adapter, fake mailer, PostgreSQL counters and migration safeguards are recorded above as design decisions with limitations. No production implementation or migration has run.
