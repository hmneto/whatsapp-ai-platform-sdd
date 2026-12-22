# Feature Specification: Uso de provedores reais de IA

**Feature Branch**: `002-real-llm-providers`

**Created**: 2026-12-22

**Status**: Accepted

**Input**: User description: "Permitir que o usuário utilize provedores reais de inteligência artificial, inicialmente Ollama e OpenRouter, na aplicação de chat existente. Preservar o histórico das conversas, o isolamento entre usuários, as garantias de concorrência e o tratamento de falhas implementados na feature anterior. Definir critérios de aceitação verificáveis para a comunicação com cada provedor real."

## Clarifications

### Session 2026-12-22

- Q: O que deve ser obrigatório para considerar a integração com Ollama e OpenRouter aceita? → A suíte automatizada determinística e offline é obrigatória; smoke tests reais, executados separadamente, também são obrigatórios para ambos os provedores. A feature só será integralmente aceita após aprovação dos testes determinísticos e dos dois smoke tests reais. A indisponibilidade de um provedor mantém somente sua validação real pendente e não bloqueia a suíte determinística.

## User Scenarios & Testing

### User Story 1 - Conversar usando Ollama (Priority: P1)

Como usuário do chat, quero receber respostas de um modelo disponível no Ollama configurado para a aplicação, para usar um provedor executado localmente.

**Why this priority**: Ollama permite exercitar um provedor real sem depender de uma API paga.

**Independent Test**: Configurar a aplicação para um Ollama de teste com um modelo disponível, enviar uma mensagem pelo chat e confirmar uma resposta não vazia associada à conversa.

**Acceptance Scenarios**:

1. **Given** Ollama está configurado e acessível e o modelo configurado está disponível, **When** um usuário envia uma mensagem válida, **Then** o chat recebe uma resposta não vazia do modelo e apresenta a mensagem enviada e a resposta na conversa selecionada.
2. **Given** uma conversa possui mensagens anteriores, **When** o usuário envia uma continuação usando Ollama, **Then** o provedor recebe as mensagens anteriores dessa conversa em ordem, sem conteúdo de outras conversas.
3. **Given** Ollama está inacessível ou o modelo configurado não está disponível, **When** o usuário envia uma mensagem válida, **Then** recebe uma indicação segura de falha, a mensagem do usuário permanece no histórico e nenhuma resposta de assistente é adicionada.
4. **Given** o ambiente de smoke test tem Ollama acessível e o modelo configurado disponível, **When** o procedimento real de smoke test é executado separadamente da suíte padrão, **Then** uma resposta não vazia é recebida e persistida na conversa correta e o resultado observado é registrado em `quickstart.md`.

---

### User Story 2 - Conversar usando OpenRouter (Priority: P1)

Como usuário do chat, quero receber respostas de um modelo disponível pelo OpenRouter configurado para a aplicação, para usar um provedor hospedado.

**Why this priority**: OpenRouter permite acessar um provedor hospedado por meio de configuração do servidor, mantendo o mesmo fluxo de conversa.

**Independent Test**: Configurar a aplicação com credencial e modelo de teste válidos, enviar uma mensagem pelo chat e confirmar que uma resposta não vazia é retornada e persistida na conversa correta.

**Acceptance Scenarios**:

1. **Given** OpenRouter está configurado com credencial válida e modelo disponível, **When** um usuário envia uma mensagem válida, **Then** o chat recebe uma resposta não vazia do modelo e apresenta ambas as mensagens na conversa selecionada.
2. **Given** uma conversa possui mensagens anteriores, **When** o usuário envia uma continuação usando OpenRouter, **Then** o provedor recebe o contexto ordenado daquela conversa, sem mensagens de outras conversas ou usuários.
3. **Given** a credencial está ausente ou é rejeitada, **When** o usuário envia uma mensagem válida, **Then** recebe uma indicação segura de falha, a mensagem do usuário permanece no histórico e nenhuma resposta de assistente é adicionada; a credencial não aparece na interface, resposta da API ou registros de diagnóstico.
4. **Given** o ambiente de smoke test tem conectividade, credencial e modelo OpenRouter válidos, **When** o procedimento real de smoke test é executado separadamente da suíte padrão, **Then** uma resposta não vazia é recebida e persistida na conversa correta e o resultado observado é registrado em `quickstart.md` sem expor a credencial.

---

### User Story 3 - Manter o comportamento confiável do chat (Priority: P1)

Como usuário do chat, quero que a troca do provedor não altere o histórico, a privacidade ou o comportamento de concorrência, para continuar usando as conversas existentes de forma confiável.

**Why this priority**: Provedores reais introduzem falhas de rede, autenticação e tempo de resposta, mas não devem quebrar garantias existentes.

**Independent Test**: Executar mensagens com um provedor configurado e verificar histórico, isolamento entre identidades, rejeição de turnos concorrentes, limite de tempo e recuperação após falha.

**Acceptance Scenarios**:

1. **Given** o usuário tem uma conversa existente, **When** alterna o provedor configurado entre Ollama e OpenRouter em execuções separadas, **Then** a conversa e suas mensagens anteriores continuam acessíveis ao mesmo usuário e em ordem.
2. **Given** dois usuários possuem conversas distintas, **When** cada um envia uma mensagem usando qualquer provedor suportado, **Then** cada provedor recebe somente o contexto autorizado para a conversa selecionada.
3. **Given** um turno está em processamento em uma conversa, **When** outra requisição envia uma mensagem para a mesma conversa, **Then** a requisição concorrente recebe `409 Conflict` sem alterar o histórico; uma conversa diferente pode continuar em paralelo.
4. **Given** um provedor falha, retorna conteúdo inválido ou excede o limite de 30 segundos, **When** a tentativa termina, **Then** o usuário recebe uma indicação de falha, a mensagem aceita permanece no histórico, nenhuma resposta inválida é persistida e uma nova tentativa pode prosseguir após a liberação da proteção do turno.
5. **Given** a proteção de um turno é perdida durante a geração, **When** o provedor retorna uma resposta tardia, **Then** a resposta é descartada, não é persistida por uma sessão substituta e outro processo pode iniciar um turno válido na conversa.

### Edge Cases

- Ollama pode estar acessível, mas o nome do modelo configurado pode não existir ou o modelo pode não estar carregado.
- OpenRouter pode rejeitar credenciais, modelo ou cota, ou estar temporariamente indisponível.
- Um provedor pode retornar resposta vazia, malformada ou sem conteúdo textual utilizável.
- Uma resposta pode chegar depois de expirar o limite de 30 segundos; ela não deve ser persistida para o turno encerrado.
- Se a sessão que mantém a proteção do turno for perdida, a aplicação não pode persistir uma resposta tardia sob uma sessão substituta.
- Uma falha após a aceitação da mensagem do usuário não remove mensagens anteriores nem cria uma resposta fictícia.
- Uma falha ao liberar a proteção do turno mantém as regras de invalidação da conexão já definidas.
- Dados de uma conversa de outra identidade não podem ser incluídos no contexto enviado a nenhum provedor.
- Credenciais e cabeçalhos de autorização não podem ser expostos na interface, respostas da API ou registros de diagnóstico.
- Testes automatizados não podem depender de uma conta paga ou de chamadas reais ao OpenRouter.

## Requirements

### Functional Requirements

- **FR-001**: A aplicação MUST permitir que o operador configure Ollama ou OpenRouter como provedor ativo para o chat existente.
- **FR-002**: Quando Ollama estiver ativo e acessível com o modelo configurado disponível, o sistema MUST enviar a mensagem válida e o contexto ordenado da conversa selecionada e retornar uma resposta textual utilizável.
- **FR-003**: Quando OpenRouter estiver ativo com credencial válida e modelo disponível, o sistema MUST enviar a mensagem válida e o contexto ordenado da conversa selecionada e retornar uma resposta textual utilizável.
- **FR-004**: O sistema MUST manter credenciais de provedores no lado servidor e MUST NOT incluí-las na interface, nas respostas da API ou nos registros de diagnóstico.
- **FR-005**: O sistema MUST validar deterministicamente que a resposta do provedor é texto não vazio antes de persistir uma mensagem do assistente.
- **FR-006**: Para indisponibilidade, credencial rejeitada, modelo indisponível, resposta inválida ou timeout, o sistema MUST apresentar uma falha compreensível, preservar a mensagem aceita do usuário e o histórico anterior, e não persistir resposta de assistente inválida ou inexistente.
- **FR-007**: A espera por uma resposta de provedor MUST respeitar o limite de 30 segundos já definido para o chat; resultados tardios não podem ser associados a um turno encerrado.
- **FR-008**: A troca do provedor ativo MUST preservar as conversas e mensagens existentes; cada conversa MUST continuar acessível apenas à identidade demonstrativa autorizada.
- **FR-009**: O uso de qualquer provedor suportado MUST permitir somente um turno ativo por conversa, rejeitar concorrentes com `409 Conflict` antes de gravar, permitir turnos simultâneos em conversas diferentes e liberar a proteção do turno para novas tentativas após sucesso ou falha. Se a proteção for perdida durante a geração, a aplicação MUST descartar a resposta tardia e MUST NOT persistir o resultado usando uma sessão substituta.
- **FR-010**: O núcleo de conversação MUST continuar independente do fornecedor e do canal de comunicação.
- **FR-011**: A suíte automatizada padrão MUST validar contratos, comportamento e falhas dos provedores usando substitutos determinísticos, sem depender de internet, credenciais, modelos locais ou custos de utilização.
- **FR-012**: O operador MUST conseguir manter o provedor fake disponível para testes sem custo e sem configurar credenciais reais.
- **FR-013**: A aceitação integral MUST exigir smoke tests reais separados da suíte padrão, comprovando comunicação efetiva com Ollama e OpenRouter. Os procedimentos e resultados observados MUST ser registrados em `quickstart.md`; resultados não executados MUST permanecer identificados como pendentes, sem serem inferidos ou inventados.
- **FR-014**: A indisponibilidade de Ollama ou OpenRouter MUST manter pendente somente o smoke test correspondente e MUST NOT impedir a execução ou aprovação da suíte determinística padrão.

### Key Entities

- **Configuração de provedor**: Seleção do provedor ativo e os parâmetros necessários para alcançá-lo; credenciais permanecem privadas ao servidor.
- **Resposta do provedor**: Texto produzido pelo modelo, que precisa ser validado antes de ser apresentado ou persistido.
- **Conversa e mensagem**: Entidades existentes que mantêm identidade proprietária, ordem e histórico independentemente do provedor ativo.

## Success Criteria

### Measurable Outcomes

- **SC-001**: Em 100% dos cenários positivos de Ollama com serviço e modelo disponíveis, uma mensagem válida resulta em resposta textual não vazia na conversa correta.
- **SC-002**: Em 100% dos cenários positivos de OpenRouter com credencial e modelo válidos, uma mensagem válida resulta em resposta textual não vazia na conversa correta.
- **SC-003**: Em 100% dos cenários de continuação, o contexto recebido pelo provedor contém as mensagens da conversa selecionada em ordem e nenhuma mensagem de outra conversa ou identidade.
- **SC-004**: Em 100% dos cenários de indisponibilidade, credencial inválida, modelo ausente, resposta inválida ou timeout, não é persistida resposta de assistente inexistente e o histórico anterior permanece intacto.
- **SC-005**: Em 100% dos cenários de concorrência, uma segunda requisição à mesma conversa é rejeitada sem gravação adicional, enquanto conversas diferentes podem progredir simultaneamente; respostas tardias após perda de sessão não são persistidas por conexão substituta.
- **SC-006**: A suíte automatizada padrão é reproduzível sem acesso à internet, credenciais, modelos locais ou custos de utilização.
- **SC-007**: Em todos os cenários automatizados de configuração e falha, nenhuma credencial real aparece em conteúdo visível ao usuário ou em registros de diagnóstico.
- **SC-008**: Os fluxos de usuário recebem uma indicação de timeout ou falha até o limite já definido de 30 segundos, e podem prosseguir com um novo turno após limpeza da proteção anterior.
- **SC-009**: A feature só é integralmente aceita quando a suíte determinística padrão e os smoke tests reais de Ollama e OpenRouter forem aprovados, com procedimentos e resultados observados registrados em `quickstart.md`; enquanto algum provedor real estiver indisponível, sua validação fica explicitamente pendente.

## Assumptions

- O operador configura um único provedor ativo para a aplicação; seleção individual de provedor por usuário ou conversa não faz parte desta feature.
- A identidade demonstrativa destina-se exclusivamente à demonstração e aos testes; ela não comprova a identidade real do usuário nem substitui um mecanismo de autenticação de produção. A implementação de autenticação real permanece fora do escopo desta feature.
- Ollama e OpenRouter são os únicos provedores reais no escopo inicial; o provedor fake da aplicação anterior continua disponível.
- A infraestrutura, disponibilidade e permissões para usar um serviço Ollama ou uma conta OpenRouter são fornecidas fora do chat.
- Credenciais OpenRouter são configuradas no ambiente do servidor e nunca solicitadas ou armazenadas pela interface.
- A suíte automatizada padrão usa respostas simuladas e não requer internet, credenciais, modelos locais ou custos; os smoke tests reais de ambos os provedores são executados em separado e são obrigatórios para a aceitação integral.
- Requisitos de conversa, identidade, limite de mensagem, concorrência, histórico e timeout da feature anterior continuam vigentes.

## Out of Scope

- Escolha de provedor por usuário final ou por conversa.
- Gerenciamento de contas, credenciais ou cobrança de provedores pela interface.
- Novos provedores além de Ollama e OpenRouter.
- Agentes, chamadas de ferramentas, mídia, RAG, memória externa, fine-tuning ou ações de negócio.
- Implementação de autenticação real para produção.
- Alterar autenticação demonstrativa, persistência, política de histórico ou regras de concorrência existentes.
