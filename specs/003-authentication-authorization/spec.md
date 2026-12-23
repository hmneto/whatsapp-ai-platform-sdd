# Feature Specification: Autenticação e autorização

**Feature Branch**: `003-authentication-authorization`

**Created**: 2026-12-22

**Status**: Draft

**Input**: User description: "Implementar autenticação e autorização reais na aplicação de chat existente, substituindo o mecanismo de identidade demonstrativa utilizado nas features anteriores. Permitir cadastro, login e logout, proteger páginas e recursos, autorizar pelo proprietário, armazenar senhas com segurança, encerrar sessões e preservar as garantias do chat, histórico, provedores e observabilidade. Definir o comportamento de dados de identidades demonstrativas existentes."

## Clarifications

### Session 2026-12-22

- Q: Como tratar usuários, conversas e mensagens demonstrativas existentes? → A: Zerar esses dados antes da ativação e iniciar a aplicação sem o histórico demonstrativo; não transferir automaticamente esses recursos para contas reais.
- Q: Qual política temporal deve encerrar uma sessão? → A: Expirar após 30 minutos sem atividade ou ao atingir 12 horas desde o início, o que ocorrer primeiro.
- Q: Como transportar a sessão autenticada no navegador sem expor o token na interface ou no corpo da API? → A: Usar um cookie de sessão protegido, enviado pelo navegador, sem expor o token à página, ao JavaScript, ao corpo de respostas ou aos logs.
### Session 2026-12-23

- Q: Uma conta pode manter várias sessões válidas e quais são encerradas no logout? → A: Permitir sessões independentes em vários navegadores/dispositivos; o logout invalida somente a sessão usada naquela instância do navegador.
- Q: O que ocorre com uma mensagem já aceita quando a sessão termina durante a geração da resposta? → A: O turno continua normalmente e suas mensagens são persistidas na conversa da conta; a resposta pode ser consultada após novo login.
- Q: Como impedir que outro site envie ações usando o cookie de sessão do navegador? → A: Exigir um token CSRF vinculado à sessão em operações autenticadas que alteram estado e validar a origem no cadastro e no login.
- Q: Como reduzir enumeração de contas e tentativas automatizadas de autenticação? → A: Exigir confirmação de posse do e-mail antes de habilitar a conta, não revelar no cadastro se o endereço já existe e limitar tentativas de cadastro e login.
- Q: Quais identificadores devem ser considerados ao limitar tentativas repetidas? → A: Aplicar limites temporários por conta/endereço e por rede de origem; definir os limiares e a duração no planejamento antes da implementação.
- Q: O que a interface deve fazer se a sessão expirar enquanto o chat continua aberto? → A: Ao receber `401` de uma operação privada, redirecionar para login e informar que a sessão expirou.
- Q: Quais eventos de autenticação devem ser registrados sem armazenar dados pessoais ou segredos? → A: Registrar categorias de cadastro, login, verificação de e-mail, ciclo de sessão, bloqueio por tentativas e rejeição CSRF, usando apenas correlação aleatória de requisição e sem dados pessoais, credenciais, tokens ou conteúdo.
- Q: O que ocorre se logout e criação de conversa acontecem ao mesmo tempo? → A: Se o logout for confirmado antes da criação, a conversa não é persistida; a interface permanece no login e descarta respostas privadas tardias. Mensagens já aceitas seguem o pipeline próprio definido em FR-016.
- Q: O que ocorre quando dois cadastros usam simultaneamente o mesmo e-mail normalizado? → A: Criar no máximo uma conta e responder aos pedidos sem revelar qual encontrou o endereço já cadastrado.
- Q: Como a pessoa confirma que tem acesso ao e-mail usado no cadastro? → A: Enviar um link temporário de uso único; ao abri-lo, a pessoa confirma o endereço e pode entrar. Definir a validade exata no planejamento antes da implementação.
- Q: Quais requisitos básicos de acessibilidade os formulários de cadastro e login devem cumprir? → A: Usar rótulos claros, permitir navegação por teclado, mostrar o foco e associar mensagens de erro aos campos para tecnologias assistivas.
- Q: Como impedir que uma pessoa ative uma senha escolhida por outra pessoa que usou seu e-mail no cadastro? → A: Solicitar somente o e-mail no cadastro; após abrir um link de confirmação válido, a pessoa escolhe sua senha, e só então a conta é criada e habilitada.
- Q: O que a interface deve oferecer para um link de confirmação expirado ou já utilizado? → A: Exibir uma mensagem genérica e permitir solicitar novo envio sem revelar o estado da conta; o reenvio segue os limites antiabuso aprovados.
- Q: Os avisos de sessão expirada e link de confirmação inválido devem ser anunciados por leitores de tela? → A: Sim; avisos de sessão expirada, link inválido e resultado do reenvio devem ser perceptíveis visualmente e programaticamente para tecnologias assistivas.
- Q: Quais operações de conversas e mensagens devem ser autorizadas nesta feature? → A: Aplicar autorização às operações existentes de listar/criar conversas, consultar histórico e enviar mensagens; não acrescentar alteração nem exclusão de conversas ou mensagens.
- Q: Como avaliar usabilidade sem inferir resultados de uma população de usuários? → A: Conduzir sessões guiadas reproduzíveis, registrar cada fluxo e seu tempo, e aprovar uma sessão somente se cadastro, login e logout forem concluídos sem ajuda, cada um em até dois minutos.
- Q: Quais partes da identidade demonstrativa devem sair da aplicação? → A: Remover também `GET /api/demo-users` e componentes usados exclusivamente por essa identidade; preservar componentes compartilhados pelo chat e pelos provedores.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Criar conta e entrar no chat (Priority: P1)

Como novo usuário, quero criar uma conta individual e entrar com minhas credenciais para usar o chat com uma identidade reconhecida pelo sistema.

**Why this priority**: Cadastro e login são a entrada necessária para substituir a identidade demonstrativa por identidade real.

**Independent Test**: Solicitar cadastro com e-mail, confirmar o link recebido, definir uma senha, entrar com as credenciais e confirmar que a aplicação identifica a conta autenticada sem aceitar uma identidade escolhida pelo navegador.

**Acceptance Scenarios**:

1. **Given** uma pessoa informa um e-mail, **When** solicita cadastro, **Then** recebe resposta genérica e instruções para verificar o e-mail; nenhum acesso privado é criado antes da confirmação.
2. **Given** uma conta existente, **When** o usuário informa credenciais válidas, **Then** entra na aplicação e recebe acesso somente à própria área privada.
3. **Given** já existe uma conta com o mesmo identificador, **When** outra pessoa tenta cadastrá-lo, **Then** a resposta externa não revela que o endereço já está cadastrado e nenhuma segunda conta é criada.
4. **Given** um endereço ainda não confirmado ou credenciais inválidas, **When** a pessoa tenta entrar, **Then** recebe uma mensagem genérica que não revela se a conta existe nem qual campo falhou.
5. **Given** uma pessoa abre dentro da validade o link de uso único enviado ao e-mail informado no cadastro, **When** define uma senha com pelo menos 12 caracteres, **Then** a conta é criada e habilitada, e ela pode iniciar uma sessão autenticada.

---

### User Story 2 - Usar o chat sob autorização própria (Priority: P1)

Como usuário autenticado, quero acessar e continuar somente minhas conversas para que meu histórico e minhas mensagens não sejam visíveis a outras contas.

**Why this priority**: O chat é a funcionalidade principal e deve manter o isolamento ao trocar a identidade demonstrativa por autenticação real.

**Independent Test**: Com duas contas autenticadas e conversas distintas, confirmar que cada pessoa lista, consulta e continua somente suas conversas e que chamadas sem sessão não recebem conteúdo privado.

**Acceptance Scenarios**:

1. **Given** uma conta autenticada com conversas anteriores, **When** abre o chat, **Then** encontra o próprio histórico em ordem e consegue continuar uma conversa.
2. **Given** uma conta autenticada tenta listar, consultar o histórico ou enviar uma mensagem em conversa de outra conta, **When** solicita uma operação existente, **Then** a operação é negada, nenhum conteúdo é revelado e nenhum dado da conversa alheia é alterado.
3. **Given** uma pessoa não autenticada solicita uma página ou operação privada, **When** a aplicação trata a solicitação, **Then** a página encaminha para login e a operação não retorna dados privados.
4. **Given** um cliente envia um identificador de outra conta, **When** solicita uma operação privada, **Then** o sistema ignora esse identificador como prova de identidade e usa somente a conta validada na sessão.

---

### User Story 3 - Encerrar e expirar sessões com segurança (Priority: P1)

Como usuário, quero sair da aplicação e ter minha sessão encerrada após o período definido para que uma sessão antiga não continue autorizando acesso.

**Why this priority**: Sessões que não podem ser encerradas ou que permanecem válidas indefinidamente colocam em risco o acesso às conversas.

**Independent Test**: Entrar, sair e tentar reutilizar a sessão encerrada; repetir após o prazo de expiração aprovado e verificar que ambos os casos exigem novo login.

**Acceptance Scenarios**:

1. **Given** uma sessão válida, **When** o usuário escolhe sair, **Then** a sessão deixa de autorizar imediatamente novas solicitações privadas.
2. **Given** uma sessão ficou sem atividade por 30 minutos, **When** o usuário solicita uma página ou operação privada, **Then** precisa autenticar-se novamente e não recebe dados privados.
3. **Given** uma sessão teve atividade recente mas alcançou 12 horas desde o início, **When** o usuário solicita um recurso privado, **Then** precisa autenticar-se novamente.
4. **Given** uma sessão encerrada ou expirada, **When** o cliente tenta reutilizar seu identificador, **Then** o sistema recusa a sessão e não restaura o acesso.

---

### User Story 4 - Preservar o chat e as integrações existentes (Priority: P1)

Como usuário autenticado, quero continuar usando o chat com os provedores já disponíveis sem perder histórico, isolamento, concorrência ou tratamento seguro de falhas.

**Why this priority**: A autenticação deve proteger o produto existente sem degradar suas garantias ou integrações.

**Independent Test**: Autenticar duas contas, executar fluxos de chat com Fake e provedores reais disponíveis e confirmar histórico, propriedade, conflitos de turno, falhas seguras e medições de latência.

**Acceptance Scenarios**:

1. **Given** uma conta autenticada envia uma mensagem e o provedor configurado responde, **When** o turno termina, **Then** as mensagens são persistidas e ficam associadas à conta proprietária da conversa.
2. **Given** um turno já está em processamento em uma conversa, **When** outra sessão solicita um turno concorrente nessa mesma conversa, **Then** o conflito e a proteção do turno continuam funcionando como antes; conversas diferentes continuam independentes.
3. **Given** Fake, Ollama ou OpenRouter falha, demora além do limite ou devolve conteúdo inválido, **When** o turno termina, **Then** a mensagem aceita e o histórico anterior são preservados, uma resposta inválida não é gravada e a falha é apresentada sem dados sensíveis.
4. **Given** o sistema registra operações de autenticação ou chamadas a provedores, **When** os eventos são consultados para diagnóstico, **Then** senhas, credenciais e identificadores de sessão utilizáveis não aparecem nos registros.

### Edge Cases

- Duas tentativas simultâneas de cadastro usam o mesmo identificador de conta.
- Uma pessoa tenta descobrir se um identificador de conta existe por meio de cadastro ou login.
- Um link de confirmação de e-mail expirado ou já utilizado é apresentado novamente; a interface informa genericamente que não pode ser usado e permite solicitar novo envio sem revelar o estado da conta.
- Uma sessão expira enquanto uma página do chat está aberta; ao receber `401` de uma operação privada, a interface redireciona para login e informa que a sessão expirou.
- Logout e criação de conversa podem ocorrer ao mesmo tempo; se o logout for confirmado primeiro, a criação é recusada e não persiste.
- Uma resposta privada de leitura recebida após o logout não deve ser exibida nem reabrir o chat.
- Logout acontece enquanto outra aba ainda mantém uma cópia da sessão.
- Um usuário autenticado tenta usar o identificador demonstrativo de outra pessoa.
- Conversas antigas pertencem a identidades demonstrativas que não comprovam identidade real.
- Um turno de chat está aguardando um provedor quando a sessão do usuário termina.
- Um provedor falha durante a transição para uma sessão expirada ou encerrada.
- Um usuário tenta acessar uma conversa alheia por URL ou por identificador enviado em uma solicitação.
- Os dados de identidades demonstrativas podem ser apagados ao iniciar a autenticação real, conforme a decisão aprovada, e não podem ser atribuídos automaticamente a uma conta real.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST iniciar cadastro solicitando um e-mail; somente após a pessoa abrir um link válido de confirmação ela MUST definir uma senha de pelo menos 12 caracteres. A conta e sua senha MUST ser criadas somente após essa confirmação; antes dela, não pode existir conta autenticável nem acesso privado.
- **FR-002**: O sistema MUST garantir que cada identificador de conta seja único após normalização; o identificador padrão desta especificação é um endereço de e-mail. Tentativas simultâneas de cadastro com o mesmo endereço MUST criar no máximo uma conta e MUST receber respostas externas que não revelem qual tentativa encontrou uma conta existente.
- **FR-003**: O sistema MUST armazenar senhas de forma que o valor original não possa ser recuperado do armazenamento e MUST comparar credenciais sem expor a representação armazenada.
- **FR-004**: O sistema MUST permitir login e MUST rejeitar credenciais inválidas com uma resposta genérica que não permita distinguir conta inexistente de senha incorreta.
- **FR-005**: O sistema MUST estabelecer a identidade de operações privadas somente a partir de uma sessão autenticada validada pelo servidor, nunca de um identificador de usuário fornecido pelo cliente.
- **FR-006**: O sistema MUST permitir logout e invalidar somente a sessão usada naquela instância do navegador antes de autorizar qualquer solicitação privada subsequente. Sessões independentes da mesma conta em outros navegadores/dispositivos MUST permanecer válidas.
- **FR-007**: O sistema MUST expirar uma sessão após 30 minutos sem atividade ou após 12 horas desde seu início, o que ocorrer primeiro.
- **FR-008**: O sistema MUST proteger páginas e operações privadas; páginas solicitadas sem autenticação MUST encaminhar para login e operações privadas sem autenticação MUST recusar a solicitação sem retornar dados privados.
- **FR-009**: O sistema MUST autorizar, pela propriedade da conta autenticada, as operações existentes de listar e criar conversas, consultar mensagens do histórico e enviar mensagens; tentativas não autorizadas MUST revelar nenhum conteúdo nem alterar recursos alheios. Esta feature MUST NOT acrescentar operações de alteração ou exclusão de conversas ou mensagens.
- **FR-010**: O sistema MUST remover completamente o mecanismo de identidade demonstrativa, incluindo o endpoint `GET /api/demo-users`, o header `X-Demo-User-Id`, seletores de identidade, seed e componentes usados exclusivamente por esse mecanismo. Componentes compartilhados necessários ao chat, histórico e provedores MUST ser preservados.
- **FR-011**: O sistema MUST NOT permitir que uma sessão encerrada ou expirada volte a autorizar acesso por reutilização de identificador ou estado mantido pelo cliente.
- **FR-012**: Senhas, credenciais de autenticação e identificadores de sessão utilizáveis MUST NOT aparecer em páginas, respostas de corpo, mensagens de erro ou registros de diagnóstico; a sessão do navegador MAY ser transportada exclusivamente por cookie protegido, inacessível ao JavaScript.
- **FR-013**: Antes de disponibilizar autenticação real, o sistema MUST apagar os usuários, conversas e mensagens demonstrativos existentes; novas contas MUST iniciar sem histórico legado e nenhum recurso demonstrativo pode ser atribuído a uma conta real.
- **FR-014**: O sistema MUST preservar envio de mensagens, respostas, histórico ordenado e isolamento entre proprietários existentes no chat.
- **FR-015**: A troca de identidade MUST preservar os provedores Fake, Ollama e OpenRouter, bem como o mapeamento seguro de falhas e o limite de tempo já definidos.
- **FR-016**: O sistema MUST preservar a regra de um turno em processamento por conversa, a rejeição de concorrentes e o descarte de respostas tardias quando a sessão de proteção do turno for perdida. Uma vez aceita e iniciada, uma mensagem MUST continuar sendo processada mesmo que a sessão de autenticação do navegador termine; o turno e sua resposta MUST ser persistidos na conversa da conta, disponíveis após novo login.
- **FR-017**: A aplicação MUST registrar eventos categorizados de tentativa/resultado de cadastro, login e verificação de e-mail; criação, revogação e expiração de sessão; bloqueio por limite de tentativas; rejeição CSRF; e falhas/duração de chamadas a provedores. Os registros MUST usar somente um identificador aleatório de correlação de requisição e MUST NOT conter e-mail, IP, identificador de conta/sessão, senha, token de verificação, token CSRF, credenciais de provedor ou conteúdo de mensagens.
- **FR-018**: O sistema MUST manter a interface de cadastro, login e logout e MUST encaminhar usuários não autenticados para a tela de login quando tentarem acessar o chat. Se uma operação privada retornar `401` enquanto a página do chat está aberta, a interface MUST redirecionar para login e informar que a sessão expirou. Após logout, a interface MUST permanecer no login e descartar respostas privadas tardias, sem reexibir o chat ou seu conteúdo.
- **FR-019**: A autenticação real MUST ser obrigatória para todas as operações privadas; nenhum caminho de compatibilidade com identidades demonstrativas poderá contornar a autenticação.
- **FR-020**: Operações autenticadas que alteram estado MUST exigir um token CSRF válido vinculado à sessão. Cadastro e login MUST validar que a origem da solicitação corresponde à origem configurada da aplicação. Solicitações sem token CSRF válido ou com origem rejeitada MUST ser recusadas sem alterar estado.
- **FR-021**: O sistema MUST exigir confirmação da posse do e-mail antes de habilitar uma conta para login ou acesso privado. Respostas de cadastro MUST NOT revelar se um endereço já possui conta. O sistema MUST limitar temporariamente tentativas repetidas de cadastro, login e reenvio do link por conta/endereço e por rede de origem; limiares e duração MUST ser definidos no planejamento antes da implementação. Tentativas bloqueadas MUST ser recusadas sem revelar se a conta existe.
- **FR-022**: Se uma solicitação de criação de conversa e o logout ocorrerem simultaneamente, uma criação cuja confirmação ocorra depois da confirmação do logout MUST ser recusada sem persistir conversa. Se a criação for confirmada primeiro, a conversa permanece pertencendo à conta; o logout impede solicitações privadas subsequentes daquela sessão.
- **FR-023**: A confirmação de e-mail MUST usar um link temporário de uso único enviado ao endereço informado. Abrir um link válido confirma a posse e permite que a pessoa defina a senha que será armazenada para a nova conta; somente após definir uma senha válida a conta é criada e habilitada. Links expirados ou já utilizados MUST ser recusados sem criar ou habilitar conta. Para link expirado ou usado, a interface MUST exibir mensagem genérica e permitir solicitar novo envio sem revelar o estado da conta; o reenvio MUST obedecer aos limites de FR-021. A duração da validade MUST ser definida no planejamento antes da implementação.
- **FR-024**: Os formulários de cadastro e login MUST fornecer rótulos claros, permitir operação integral por teclado, apresentar foco visível e associar mensagens de erro aos campos de forma perceptível a tecnologias assistivas. Avisos de sessão expirada, link inválido e resultado de reenvio MUST ser perceptíveis visualmente e programaticamente para tecnologias assistivas.

### Key Entities *(include if feature involves data)*

- **Conta**: identidade individual única que pode autenticar-se e possuir conversas.
- **Credencial**: identificador da conta e segredo fornecido para provar acesso; o segredo original não é recuperável a partir do armazenamento.
- **Sessão autenticada**: estado temporário validado pelo servidor que associa solicitações a uma conta e pode ser encerrado ou expirar.
- **Conversa**: histórico existente associado a uma conta proprietária, protegido por autorização em cada operação.
- **Mensagem**: conteúdo ordenado que pertence a uma conversa e mantém seu comportamento atual independentemente do provedor de IA.
- **Identidade demonstrativa legada**: identidade não autenticada usada pelas features anteriores e que pode possuir conversas históricas sem comprovar propriedade por uma pessoa real.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em 100% dos cenários automatizados, informar um e-mail não cria uma conta autenticável; após abrir link válido e definir senha de pelo menos 12 caracteres, a conta é criada e consegue entrar e acessar sua área privada.
- **SC-002**: Em 100% dos cenários automatizados de credenciais inválidas, a solicitação é recusada sem indicar se a conta existe ou se a senha está incorreta.
- **SC-003**: Em 100% dos cenários automatizados sem sessão válida, nenhuma página ou operação privada retorna conteúdo protegido.
- **SC-004**: Em 100% dos cenários automatizados de acesso entre contas, a listagem contém somente conversas da conta autenticada; tentativas de consultar o histórico ou enviar mensagens para conversas alheias são recusadas sem revelar conteúdo nem alterar recursos.
- **SC-005**: Em 100% dos cenários automatizados de logout e expiração, a sessão antiga não autoriza uma solicitação privada subsequente.
- **SC-006**: Em 100% dos cenários automatizados, credenciais e identificadores de sessão utilizáveis estão ausentes de respostas e registros.
- **SC-007**: Todos os cenários de regressão aprovados das features 001 e 002 continuam passando com autenticação real: histórico, isolamento, turnos concorrentes, falhas, timeouts e adaptores Fake, Ollama e OpenRouter.
- **SC-008**: Na ativação da autenticação real, 100% dos usuários, conversas e mensagens demonstrativos existentes são removidos, novas contas começam sem histórico legado e nenhum recurso demonstrativo é associado a uma conta real.
- **SC-009**: Em cada sessão de avaliação guiada, sob as condições e cenários definidos abaixo, o participante conclui sem ajuda o cadastro, o login e o logout, cada fluxo em até 2 minutos. O avaliador registra duração, conclusão e qualquer assistência para cada fluxo; uma sessão é aprovada somente se os três forem concluídos sem assistência dentro do limite. Os resultados descrevem somente as sessões realizadas e não são generalizados como percentual de uma população.
- **SC-010**: Em 100% dos cenários de validação, uma sessão deixa de autorizar acesso após 30 minutos sem atividade ou após 12 horas desde seu início, o que ocorrer primeiro.
- **SC-011**: Em 100% dos cenários automatizados de proteção CSRF, operações autenticadas que alteram estado sem token válido e cadastro/login com origem rejeitada são recusados sem alterar estado.
- **SC-012**: Em 100% dos cenários automatizados, contas sem confirmação de posse do e-mail não conseguem autenticar-se nem acessar recursos privados; respostas de cadastro para endereços disponíveis e já cadastrados não revelam essa diferença; tentativas acima do limite definido são recusadas.
- **SC-013**: Em 100% dos cenários automatizados de expiração com o chat aberto, após uma operação privada receber `401`, a interface redireciona para login e apresenta o aviso de sessão expirada.
- **SC-014**: Em 100% dos cenários automatizados de observabilidade de autenticação, os eventos categorizados de FR-017 são registrados com correlação aleatória de requisição e sem os dados pessoais, identificadores, credenciais, tokens ou conteúdo proibidos por FR-017.
- **SC-015**: Em 100% dos cenários automatizados de logout concorrente com criação de conversa, a criação não persiste se o logout for confirmado primeiro; respostas privadas tardias não são exibidas e o chat não reabre.
- **SC-016**: Em 100% dos cenários automatizados de confirmação de e-mail, informar o endereço não cria conta autenticável; um link válido e não utilizado permite à pessoa definir a senha e então criar a conta; links expirados ou reutilizados não criam conta, mostram mensagem genérica e permitem solicitar reenvio sem revelar o estado da conta.
- **SC-017**: Em 100% dos cenários automatizados de acessibilidade, os campos de cadastro/login têm rótulos programáticos, podem ser operados por teclado, exibem foco visível e associam erros ao campo correspondente; avisos de sessão expirada, link inválido e resultado de reenvio são expostos a tecnologias assistivas.

## Assumptions

- O identificador de conta será um endereço de e-mail normalizado e único; não haverá autenticação social neste incremento.
- O cadastro e a autenticação usam uma senha definida pelo próprio usuário; redefinição de senha e MFA ficam fora do escopo. A confirmação de posse do e-mail é obrigatória antes da conta poder autenticar-se.
- A interface existente do chat continuará sendo o cliente para as contas autenticadas.
- As garantias de histórico, propriedade, concorrência, provedores, falhas, timeouts e observabilidade das features 001 e 002 continuam obrigatórias.
- Usuários, conversas e mensagens demonstrativos serão removidos antes da ativação da autenticação real; a feature não exige importação nem transferência desses dados.

**Condições da avaliação guiada de usabilidade**:

- Usar a aplicação local com provedor Fake, entrega de e-mail determinística capturada pelo teste e perfil de navegador limpo, sem sessão autenticada anterior.
- O avaliador lê um enunciado por fluxo, sem demonstrar a interface nem dar instruções adicionais; qualquer ajuda além do enunciado conta como assistência e reprova a sessão.
- **Cadastro**: informar e-mail de teste novo, abrir o link da mensagem capturada pelo mailer de teste e definir uma senha válida; o fluxo termina quando a interface confirma a criação da conta e permite seguir para login.
- **Login**: após sair, usar as credenciais dessa conta; o fluxo termina quando o chat privado é exibido.
- **Logout**: escolher sair; o fluxo termina quando a interface retorna ao login e uma navegação subsequente ao chat privado é recusada.
- Iniciar a medição após a leitura de cada enunciado e encerrá-la quando o resultado esperado daquele fluxo for visível. Registrar tempo e assistência separadamente para cadastro, login e logout.
- Não há número de participantes nem resultados presumidos nesta especificação; cada avaliação registra apenas as sessões que realmente ocorrerem.

## Out of Scope

- Transferência de usuários, conversas ou mensagens demonstrativas para contas reais.
- Operações para alterar ou excluir conversas ou mensagens; a autorização cobre somente as operações já existentes.
- Recuperação ou redefinição de senha, autenticação multifator, login social e papéis administrativos.
- Alterações nos contratos dos provedores de IA ou nas funcionalidades de chat além do que for estritamente necessário para exigir autenticação real e preservar as garantias existentes.
- Integração real com WhatsApp ou outros canais de comunicação.
