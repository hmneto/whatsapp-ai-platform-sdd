# Research: Autenticação e autorização

## Session and logout

- **Decision**: usar token opaco aleatório em cookie de navegador e manter a sessão no PostgreSQL. Persistir apenas o digest do token; validar no servidor em cada operação privada; revogar a linha no logout e recusar sessões após 30 minutos sem atividade ou 12 horas absolutas.
- **Rationale**: a especificação exige logout que invalida cópias reutilizadas e dois prazos de expiração. OWASP exige expiração idle e absoluta imposta pelo servidor e invalidação server-side no logout. O projeto já tem PostgreSQL e não precisa manter uma sessão de escrita aberta enquanto chama o LLM.
- **Alternatives considered**: JWT/signed cookie com expiração, que permanece válido até expirar; JWT com denylist, que adiciona estado de revogação; Redis, que introduz serviço de runtime. Nenhuma é necessária no MVP.
- **Source**: [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html). As janelas 30 min/12 h são decisão do produto; OWASP recomenda escolher e documentar idle e absolute timeouts conforme risco, impondo-os no servidor.

## Browser cookie and CSRF

- **Decision**: cookie de sessão `HttpOnly`, `Secure` em HTTPS, `SameSite=Lax`, escopo host-only e `Path=/`; token não aparece no JSON, DOM, JavaScript ou logs. A API exige proteção CSRF em mutações autenticadas e valida a origem no cadastro/login.
- **Rationale**: o navegador envia cookies automaticamente, por isso requests state-changing precisam de proteção CSRF. SameSite é uma camada adicional. O cookie protegido atende à decisão do usuário de transportar a sessão sem expor o token à interface.
- **Alternatives considered**: token bearer em JSON/local storage, que expõe o segredo ao JavaScript; confiar apenas em SameSite, que deixa lacunas em vários cenários; `SessionMiddleware` sozinho.
- **Sources**: [OWASP CSRF Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Cross-Site_Request_Forgery_Prevention_Cheat_Sheet.html), [OWASP Session Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Session_Management_Cheat_Sheet.html), [Starlette SessionMiddleware](https://starlette.dev/middleware/).
- **Limitation**: `Secure` exige HTTPS fora do desenvolvimento local; `HttpOnly` reduz leitura por JavaScript, mas não substitui defesa contra XSS ou CSRF.

## Password storage and invalid login

- **Decision**: usar `pwdlib[argon2]` com Argon2id recomendado pela biblioteca para criar e verificar hashes. Normalizar e-mail antes de consultar/criar; garantir unicidade também no banco. Em login para conta inexistente, verificar um hash fictício para reduzir diferenças de tempo.
- **Rationale**: OWASP recomenda hash adaptativo e memory-hard, não plaintext, criptografia reversível ou hash rápido. A documentação atual do FastAPI usa `pwdlib` e recomenda Argon2; o escopo não precisa de um framework completo de gerenciamento de usuários.
- **Alternatives considered**: SHA-256, inadequado para armazenamento de senha; bcrypt/PBKDF2, opções válidas mas não escolhidas; solução de auth de terceiros, maior escopo que cadastro/login/sessão locais.
- **Sources**: [OWASP Password Storage Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Password_Storage_Cheat_Sheet.html), [FastAPI password hashing documentation](https://fastapi.tiangolo.com/tutorial/security/oauth2-jwt/).
- **Limitations**: não existe recuperação de senha, MFA ou verificação de e-mail no escopo. O custo Argon2id deve ser medido no host da aplicação e continuar dentro do objetivo de uso interativo.

## Existing modular application and ownership

- **Decision**: a interface HTTP resolve conta autenticada e entrega seu UUID às operações de conversa. Não passar cookie ou sessão para `ConversationService` nem para adapters de IA.
- **Rationale**: hoje `routes.py` deriva identidade de `X-Demo-User-Id`, e `ConversationService` já recebe o owner UUID explicitamente. Isso permite trocar a fronteira de autenticação sem misturar sessão HTTP com chat ou provedores.
- **Alternative considered**: ler cookie dentro do serviço de conversa; rejeitada porque faria o núcleo depender do canal web.
- **Source**: inspeção local em `backend/app/interfaces/api/routes.py`, `backend/app/application/conversations.py` e `backend/app/infrastructure/models.py`.

## Demonstration data transition

- **Decision**: excluir mensagens/conversas demonstrativas e usuários demonstrativos na migration aprovada; criar as tabelas de contas/sessões e direcionar a FK das conversas para a tabela de contas. Remover o seed de demo no startup.
- **Rationale**: não há mapeamento confiável entre identidade demonstrativa e pessoa real; o usuário autorizou iniciar do zero. A exclusão deve obedecer a FK atual, removendo conversas e mensagens antes dos usuários.
- **Alternative considered**: reaproveitar IDs de demonstração ou inferir propriedade por nome; rejeitada por risco de transferir histórico à pessoa errada.
- **Limitations**: dados removidos não podem ser recuperados pelo downgrade. Migration/teste devem rodar em banco isolado; o quickstart precisa alertar que o upgrade remove o histórico demonstrativo.

## Provider and observability preservation

- **Decision**: não alterar os adapters Fake, Ollama e OpenRouter nem a estratégia de advisory lock. Manter a medição `llm_provider_call` e acrescentar eventos de auth com códigos e resultados sem PII ou segredos.
- **Rationale**: autenticação é uma fronteira de identidade. Testar o provedor fake e os contratos determinísticos preserva a suite offline; as integrações reais permanecem fora das execuções automatizadas que possam gerar custo.
- **Alternative considered**: acoplar a validação de login ao provider ou incluir conteúdo de requests nos logs; ambas aumentam superfície e exposição sem atender requisito.

## Summary of unresolved research

Não restam decisões funcionais abertas. A aprovação do cookie protegido e a política de expiração constam em `spec.md`. Não será usado token de sessão em corpo JSON, URL, página, JavaScript ou logs.
