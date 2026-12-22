# Feature Specification: Chat inteligente com histórico de conversas

**Feature Branch**: `001-chat-historico`

**Created**: 2026-12-22

**Status**: Draft

**Input**: User description: "Criar a primeira funcionalidade do projeto WhatsApp AI Platform: um chat de texto com respostas de modelo de linguagem, continuidade e histórico de conversas, interface simples de simulação, isolamento entre conversas e tratamento de indisponibilidade do provedor. Não integrar WhatsApp nem implementar código nesta etapa."

## Clarifications

### Session 2026-12-22

- Q: Como a interface de simulação deve identificar o dono de cada conversa? → A: Permitir alternar entre alguns usuários simulados e verificar que cada um só acessa suas conversas.
- Q: As conversas devem continuar disponíveis depois que o usuário fechar e reabrir a interface de simulação? → A: Sim; as conversas devem continuar disponíveis ao reabrir a interface.
- Q: Quanto tempo a interface deve aguardar uma resposta do assistente antes de informar que a tentativa falhou? → A: Aguardar até 30 segundos.
- Q: Como tratar envios simultâneos à mesma conversa? → A: Permitir um turno por vez, responder `409 Conflict` aos concorrentes, permitir turnos paralelos em conversas diferentes e liberar a proteção após sucesso, erro ou timeout.
- Q: Como avaliar a experiência educacional neste incremento? → A: Uma pessoa executa uma avaliação reproduzível com critérios objetivos e registra os resultados somente após executar os cenários.
- Q: Como responder quando o header `X-Demo-User-Id` está ausente ou contém uma identidade desconhecida? → A: Responder `401 Unauthorized`.

## User Scenarios & Testing *(mandatory)*

### User Story 1 - Conversar com o assistente (Priority: P1)

Como usuário, quero iniciar uma conversa, enviar uma mensagem de texto e receber uma resposta contextual, para obter ajuda em uma interação simples.

**Why this priority**: O envio e recebimento de uma mensagem é o valor principal da funcionalidade.

**Independent Test**: Iniciar uma conversa na interface de simulação, enviar uma mensagem válida e verificar que a mensagem enviada e a resposta do assistente aparecem associadas à conversa.

**Acceptance Scenarios**:

1. **Given** que o usuário está na interface de simulação, **When** inicia uma conversa, **Then** o sistema cria uma conversa identificável e mostra a área de mensagens vazia.
2. **Given** uma conversa nova e um provedor de IA disponível, **When** o usuário envia uma mensagem de texto válida, **Then** a mensagem do usuário é registrada e o assistente apresenta uma resposta gerada considerando o contexto disponível.
3. **Given** uma conversa com mensagens anteriores, **When** o usuário envia outra mensagem, **Then** a resposta considera as mensagens anteriores daquela conversa.
4. **Given** uma mensagem vazia, composta apenas por espaços ou maior que o limite definido, **When** o usuário tenta enviá-la, **Then** o sistema rejeita a mensagem, explica o problema e não a adiciona ao histórico.
5. **Given** que um turno está sendo processado em uma conversa, **When** outra requisição tenta enviar uma mensagem à mesma conversa, **Then** a segunda requisição recebe `409 Conflict` sem alterar o histórico.
6. **Given** turnos em processamento em conversas diferentes, **When** ambos são enviados simultaneamente, **Then** os dois podem continuar sem bloquear um ao outro.
7. **Given** uma operação da API que exige identidade demonstrativa, **When** `X-Demo-User-Id` está ausente ou é desconhecido, **Then** a API responde `401 Unauthorized` sem alterar dados.
8. **Given** a conexão PostgreSQL que mantém a proteção do turno é perdida durante a geração, **When** o provedor retorna uma resposta depois dessa perda, **Then** o sistema descarta a resposta, não a persiste e permite que outro processo adquira a proteção.

---

### User Story 2 - Retomar e consultar uma conversa (Priority: P2)

Como usuário, quero abrir uma conversa existente e consultar seu histórico, para continuar de onde parei sem misturar interações distintas.

**Why this priority**: A continuidade torna o chat útil além de uma única troca e é necessária para preservar contexto.

**Independent Test**: Criar duas conversas com conteúdos diferentes, consultar cada histórico e continuar uma delas; verificar que cada uma mostra somente suas próprias mensagens, em ordem.

**Acceptance Scenarios**:

1. **Given** uma conversa existente que pertence ao usuário, **When** o usuário a abre, **Then** o sistema apresenta suas mensagens em ordem cronológica.
2. **Given** duas conversas com históricos distintos, **When** o usuário consulta ou continua uma delas, **Then** o conteúdo e o contexto usados pertencem somente à conversa selecionada.
3. **Given** uma conversa que não pertence ao usuário ou não está disponível para ele, **When** o usuário tenta consultar ou continuar essa conversa, **Then** o sistema nega o acesso sem revelar mensagens nem confirmar dados privados da conversa.
4. **Given** dois usuários simulados com conversas próprias, **When** o usuário da simulação é alternado, **Then** somente as conversas do usuário selecionado podem ser consultadas ou continuadas.
5. **Given** uma conversa salva, **When** o usuário fecha e reabre a interface e seleciona a mesma identidade simulada, **Then** consegue encontrar e retomar a conversa com seu histórico preservado.

---

### User Story 3 - Entender falhas e testar sem custo de IA (Priority: P3)

Como usuário e estudante de engenharia de IA, quero receber uma indicação compreensível quando o serviço de IA falhar e poder exercitar o fluxo sem uma API paga, para validar o comportamento e aprender com segurança.

**Why this priority**: O fluxo de falha e a repetibilidade dos testes evitam perda de confiança e tornam o aprendizado acessível.

**Independent Test**: Executar os cenários com um provedor de teste local ou determinístico e repetir com o provedor configurado como indisponível; confirmar respostas, mensagens de falha e integridade do histórico.

**Acceptance Scenarios**:

1. **Given** uma mensagem válida e o provedor de IA indisponível ou sem resposta por 30 segundos, **When** o usuário envia a mensagem, **Then** o sistema informa que não conseguiu gerar uma resposta e orienta a tentar novamente mais tarde.
2. **Given** a falha do provedor após o envio de uma mensagem, **When** o usuário consulta o histórico, **Then** a mensagem enviada permanece íntegra, nenhuma resposta fictícia do assistente é registrada e as mensagens anteriores continuam disponíveis.
3. **Given** que o usuário executa os cenários principais em ambiente de teste, **When** usa o provedor de teste, **Then** consegue verificar o fluxo sem consumir uma API de IA paga.
4. **Given** o mesmo comportamento de conversa acessado pela interface de simulação, **When** as mensagens são enviadas e consultadas, **Then** as regras e o histórico não dependem de um canal de comunicação específico.

### Edge Cases

- Uma mensagem vazia, somente com espaços ou acima de 4.000 caracteres é rejeitada sem alterar o histórico.
- Uma conversa inexistente, de outro usuário ou sem autorização não retorna conteúdo nem confirma se ela existe.
- Uma resposta do provedor que falha, não chega em até 30 segundos ou não pode ser usada como resposta válida não cria uma resposta de assistente no histórico.
- Se a falha ocorrer depois de a mensagem do usuário ser aceita, essa mensagem permanece uma única vez no histórico; mensagens anteriores não são removidas ou reordenadas.
- Se o usuário enviar mensagens em conversas diferentes, o conteúdo de uma conversa não pode ser usado para responder na outra.
- Uma requisição concorrente rejeitada para uma conversa em processamento não persiste mensagem nem altera a sequência do histórico.
- Após sucesso, erro ou timeout do provedor, uma nova requisição à mesma conversa pode adquirir a proteção e prosseguir.
- Se a conexão física que detém a proteção for perdida durante a geração, nenhuma resposta tardia pode ser persistida por uma conexão substituta.
- A conexão que detém a proteção só pode voltar ao pool após confirmação do unlock; se a liberação não puder ser confirmada, deve ser invalidada.

## Requirements *(mandatory)*

### Functional Requirements

- **FR-001**: O sistema MUST permitir que um usuário simulado inicie uma conversa vinculada à sua identidade selecionada e receba um identificador para retomá-la.
- **FR-002**: O sistema MUST aceitar mensagens de texto com conteúdo não vazio, após remover espaços das extremidades, e com no máximo 4.000 caracteres; deve rejeitar as demais com uma explicação compreensível.
- **FR-003**: O sistema MUST solicitar ao modelo de linguagem uma resposta para cada mensagem válida, incluindo somente o contexto da conversa selecionada.
- **FR-004**: O sistema MUST armazenar mensagens válidas enviadas pelo usuário e respostas concluídas do assistente, associando cada mensagem à conversa correta, preservando a ordem cronológica e mantendo as conversas disponíveis após fechar e reabrir a interface de simulação.
- **FR-005**: O sistema MUST permitir que o usuário autorizado envie novas mensagens a uma conversa existente e que o assistente use o histórico dessa conversa como contexto.
- **FR-006**: O sistema MUST permitir consultar o histórico de uma conversa autorizada em ordem cronológica.
- **FR-007**: O sistema MUST impedir leitura ou continuação de conversa que não pertença à identidade simulada selecionada e não deve revelar seu conteúdo nem confirmar sua existência.
- **FR-008**: Quando o provedor de IA estiver indisponível, não produzir resposta utilizável em até 30 segundos, ou a sessão PostgreSQL que possui o turno for perdida, o sistema MUST apresentar uma mensagem compreensível de falha; deve preservar o histórico anterior e não registrar uma resposta de assistente que não foi gerada.
- **FR-009**: O sistema MUST oferecer uma interface simples para simular início de conversa, envio de texto, recebimento de resposta e consulta do histórico.
- **FR-010**: As regras de conversa, autorização, histórico e tratamento de falha MUST ser independentes do canal de comunicação; a interface de simulação não deve definir essas regras.
- **FR-011**: O comportamento principal MUST poder ser exercitado com um provedor de teste local ou determinístico, sem consumir uma API de IA paga.
- **FR-012**: O fluxo principal e os cenários de rejeição, isolamento e falha MUST ser verificáveis por testes automatizados reproduzíveis.
- **FR-013**: O sistema MUST permitir somente um turno em processamento por conversa. Uma requisição concorrente para a mesma conversa MUST receber `409 Conflict` antes de alterar o histórico; conversas diferentes MUST poder ser processadas simultaneamente. A proteção MUST ser compartilhada entre processos por meio do PostgreSQL. A mesma conexão física que adquire o advisory lock MUST realizar as gravações das mensagens do turno em transações curtas e independentes; nenhuma transação MUST permanecer aberta durante a chamada ao provedor. A aplicação MUST NOT reconectar nem substituir essa conexão para continuar a persistência do turno. Se a sessão for perdida, MUST cancelar quando possível e descartar qualquer resposta tardia. A conexão MUST retornar ao pool somente após confirmação do unlock; se não for possível confirmar, MUST ser invalidada.
- **FR-014**: Toda operação da API que exige `X-Demo-User-Id` MUST responder `401 Unauthorized` quando o header estiver ausente ou não identificar um usuário demonstrativo conhecido; a identidade demonstrativa MUST ser tratada como contexto de simulação, não como autenticação real.

### Key Entities *(include if feature involves data)*

- **Conversa**: Interação identificável, associada ao usuário autorizado, que contém seu próprio histórico e pode ser retomada.
- **Mensagem**: Conteúdo de texto enviado pelo usuário ou resposta concluída do assistente, associado a uma conversa e a uma posição temporal na sequência.
- **Usuário**: Pessoa que inicia e acessa conversas; o contexto de autorização determina quais conversas pode consultar ou continuar.
- **Resposta do assistente**: Resultado produzido pelo modelo para uma mensagem válida, condicionado ao contexto da conversa correspondente.

## Success Criteria *(mandatory)*

### Measurable Outcomes

- **SC-001**: Em 100% dos cenários automatizados de fluxo principal, o usuário consegue iniciar uma conversa, enviar uma mensagem válida e visualizar a resposta associada à conversa correta.
- **SC-002**: Em 100% dos cenários de histórico, as mensagens são exibidas na ordem de envio e nenhuma mensagem de outra conversa aparece no histórico consultado.
- **SC-003**: Em 100% dos casos de acesso entre usuários simulados no conjunto de avaliação, o conteúdo da conversa protegida não é retornado nem revelado.
- **SC-004**: Em 100% dos casos de mensagem vazia, composta somente por espaços ou acima de 4.000 caracteres, a entrada é rejeitada e o histórico permanece inalterado.
- **SC-005**: Em 100% dos cenários de indisponibilidade ou demora acima de 30 segundos, o usuário recebe uma indicação de falha até o limite definido, mensagens anteriores permanecem intactas e nenhuma resposta inexistente é registrada como resposta do assistente.
- **SC-006**: Todos os cenários automatizados de aceitação podem ser executados usando o provedor de teste sem chamadas a serviços pagos de IA.
- **SC-007**: Uma pessoa avaliadora consegue executar os cinco cenários documentados no protocolo de avaliação com o provedor fake; o incremento atende ao critério somente quando os cinco resultados observados passam seus critérios objetivos. Nenhum resultado é presumido antes da execução.
- **SC-008**: Em 100% dos cenários de retomada após reabrir a interface, o usuário simulado encontra o histórico previamente salvo de sua conversa sem perda ou mistura de mensagens.
- **SC-009**: Em 100% dos cenários automatizados de concorrência, uma segunda requisição à mesma conversa recebe `409 Conflict` sem inserir mensagem, conversas diferentes prosseguem em paralelo e a proteção da conversa é adquirível novamente após sucesso, erro e timeout.
- **SC-010**: Em todos os cenários automatizados de perda de sessão, a resposta tardia não é persistida, outro processo consegue adquirir o lock após a sessão original terminar, conexões sem unlock confirmado são invalidadas e um pool de uma conexão consegue concluir um turno normal sem deadlock.

## Out of Scope

- Integração real com WhatsApp.
- Processamento de imagens, documentos ou áudios.
- Geração aumentada por recuperação (RAG) ou bancos de dados vetoriais.
- Agentes especializados ou MCP.
- Fine-tuning de modelos.
- Integrações com ERP ou CRM.

## Assumptions

- A interface permite alternar entre identidades de usuários simulados para validar a propriedade das conversas e o isolamento. Criação de contas e autenticação real estão fora desta funcionalidade.
- O limite máximo de 4.000 caracteres por mensagem define uma validação inicial simples e verificável.
- O histórico deve continuar disponível entre sessões da interface de simulação. Política de retenção e exclusão de dados será especificada quando houver requisito concreto.
- Em caso de indisponibilidade após a aceitação da mensagem do usuário, ela permanece no histórico para que a falha não apague a intenção enviada; nenhuma resposta de assistente é persistida até haver uma resposta concluída.
- A interface de simulação é suficiente para esta etapa; integração real com WhatsApp e outros canais permanece fora de escopo.
- O provedor de teste pode retornar respostas fixas ou determinísticas e simular indisponibilidade, sem alegar qualidade equivalente à de um modelo de produção.
- Esta funcionalidade não executa ações externas, não interpreta mídia e não usa recuperação de documentos ou conhecimento externo.
- O objetivo educacional inclui praticar integração com modelos de linguagem, gestão de conversas e histórico, tratamento de falhas e testes reproduzíveis.
