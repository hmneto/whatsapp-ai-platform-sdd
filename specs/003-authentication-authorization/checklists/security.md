# Security Requirements Checklist: Autenticação e autorização

**Purpose**: Revisar qualidade, cobertura e consistência dos requisitos de autenticação, autorização, sessões e transição dos dados demonstrativos
**Created**: 2026-12-23
**Feature**: [spec.md](../spec.md)

**Note**: Checklist customizada de qualidade dos requisitos, baseada na feature 003.
**Review Ownership**: Esta checklist é um artefato de revisão de requisitos sob responsabilidade do reviewer. Marque `[x]` somente quando o critério de qualidade do requisito tiver sido avaliado e satisfeito.
**Marker Semantics**: `[x]` significa que o requisito foi revisado e aprovado quanto à qualidade. Não significa que a implementação foi concluída.

## Requirement Completeness

- [x] CHK001 O identificador de conta, suas regras de normalização e a regra de unicidade estão definidos sem depender de detalhes contraditórios entre spec e modelo? [Completeness, Spec §FR-001–002, Data Model §Account]
- [x] CHK002 Os requisitos de senha definem comprimento, armazenamento, validação de login e limites explicitamente fora de escopo, sem deixar política essencial implícita? [Completeness, Spec §FR-001, FR-003–004, Assumptions]
- [x] CHK003 Todas as páginas e classes de operações privadas estão identificadas, incluindo chat, histórico e operações de conta/sessão? [Coverage, Spec §FR-005–009, FR-018]
- [x] CHK004 A regra de propriedade cobre leituras e todas as mutações realmente disponíveis, sem sugerir que alteração ou exclusão de conversa faz parte do escopo se não houver tal funcionalidade? [Clarity, Spec §FR-009, SC-004]
- [x] CHK005 O que deve ser apagado na transição demonstrativa, quando isso ocorre e o estado inicial das contas reais estão definidos de modo inequívoco? [Completeness, Spec §FR-013, SC-008, Plan §Migration and Data Reset]

## Requirement Clarity

- [x] CHK006 “30 minutos sem atividade” define quais solicitações renovam atividade e se a sessão expira no limite exato? [Clarity, Spec §FR-007, SC-010]
- [x] CHK007 “12 horas desde o início” define se novo login cria nova sessão e como várias sessões simultâneas da mesma conta são tratadas? [Ambiguity, Spec §FR-007, User Story 3]
- [x] CHK008 O requisito de logout define se revoga somente a sessão atual ou todas as sessões da conta, inclusive cópias abertas em outras abas? [Clarity, Spec §FR-006, FR-011, Edge Cases]
- [x] CHK009 A regra para um turno de chat já aceito quando logout ou expiração acontece define se o turno pode concluir e persistir sua resposta? [Ambiguity, Spec §User Story 4, Edge Cases, Plan §Architecture]

## Requirement Consistency

- [x] CHK010 A autorização baseada em sessão validada é consistente com a rejeição de qualquer identidade enviada pelo cliente e com a remoção completa do mecanismo demonstrativo? [Consistency, Spec §FR-005, FR-010, FR-019]
- [x] CHK011 A limpeza de dados demonstrativos, a nova propriedade de conversas e a preservação das chaves de concorrência são consistentes entre spec, plano e modelo? [Consistency, Spec §FR-013–016, Plan §Migration and Data Reset, Data Model §Migration]
- [x] CHK012 A proibição de expor credenciais é consistente com a exceção aprovada para transportar a sessão em `Set-Cookie`, mantendo token fora de corpo, página, JavaScript e logs? [Consistency, Spec §FR-012, Clarifications, Plan §Architecture]

## Acceptance Criteria Quality

- [x] CHK013 Os critérios de cadastro e login distinguem criação válida, identificador duplicado, e-mail inválido e credencial inválida sem deixar respostas de falha ambíguas? [Measurability, Spec §US1, FR-001–004, SC-001–002]
- [x] CHK014 Os critérios de expiração permitem avaliar separadamente o limite ocioso de 30 minutos, o limite absoluto de 12 horas e a precedência do primeiro limite atingido? [Measurability, Spec §FR-007, SC-005, SC-010]
- [x] CHK015 Os critérios de isolamento especificam o resultado observável para recursos alheios sem revelar se o recurso existe? [Clarity, Spec §US2, FR-008–009, SC-003–004]

## Scenario Coverage

- [x] CHK016 Estão cobertos os fluxos de cadastro/login/logout, navegação privada sem autenticação, expiração e reuso de cookie encerrado? [Coverage, Spec §US1–3, FR-006–008, FR-011, FR-018]
- [x] CHK017 O comportamento do browser quando a sessão expira com a página aberta está definido para chamadas de leitura e mutação? [Coverage, Spec §Edge Cases, FR-007–008, FR-018]
- [x] CHK018 As respostas para cadastro duplicado e login inválido evitam enumeração de contas de forma consistente ou documentam conscientemente a diferença? [Coverage, Ambiguity, Spec §US1, FR-004, Contract §/api/auth/register, /api/auth/login]

## Edge Case Coverage

- [x] CHK019 O resultado de duas criações simultâneas para o mesmo e-mail normalizado e do logout concorrente com outra solicitação autenticada está especificado? [Coverage, Spec §Edge Cases, FR-002, FR-006]
- [ ] CHK020 Os cenários de troca/reset dos dados demonstrativos definem o resultado se a transição falhar parcialmente e se uma execução for repetida? [Coverage, Recovery Flow, Spec §FR-013, Plan §Migration and Data Reset]

## Non-Functional Requirements

- [x] CHK021 Os requisitos definem proteção contra requisições cross-site para cadastro, login e mutações autenticadas, em vez de deixar CSRF somente no plano técnico? [Gap, Security, Spec §FR-008, FR-012, Plan §Architecture]
- [x] CHK022 Os requisitos definem se tentativas repetidas de login devem ser limitadas ou se proteção contra força bruta fica explicitamente fora do escopo? [Gap, Security, Spec §FR-004, Assumptions, Out of Scope]
- [x] CHK023 As regras de registros definem quais eventos de autenticação são observáveis e quais dados pessoais, tokens e resultados sensíveis devem ser excluídos? [Completeness, Security, Spec §FR-012, FR-017, SC-006]
- [ ] CHK024 Os requisitos da interface incluem comportamento de erros e necessidades de acessibilidade para formulários de cadastro/login e aviso de sessão expirada? [Completeness, UX, Spec §FR-018, User Story 1, User Story 3]

## Dependencies & Assumptions

- [ ] CHK025 As premissas de e-mail sem verificação, ausência de recuperação de senha e ausência de MFA estão explicitamente aceitas para o público desta versão? [Assumption, Spec §Assumptions, Out of Scope]
- [x] CHK026 O uso do cookie `Secure` distingue claramente execução local e implantação HTTPS sem enfraquecer o requisito de transporte protegido em produção? [Dependency, Clarity, Spec §FR-012, Plan §Technical Context, Contract §SessionCookie]

## Ambiguities & Conflicts

- [ ] CHK027 A especificação define se a exclusão demonstrativa ocorre como parte do upgrade e qual aviso operacional impede apagar um banco diferente do banco pretendido? [Ambiguity, Destructive Change, Spec §FR-013, Plan §Migration and Data Reset, Quickstart §Prerequisites]
- [x] CHK028 Os critérios de rollback deixam claro que schema pode voltar, mas mensagens apagadas não podem ser recuperadas por downgrade? [Recovery, Consistency, Spec §FR-013, Plan §Migration and Data Reset, Data Model §Migration]

## Notes

- Todos os itens estão inicialmente desmarcados; o estado pertence ao reviewer e avalia apenas a qualidade dos requisitos.
- `$speckit-implement` lê o estado da checklist, mas não altera estes marcadores.
- A checklist built-in `requirements.md` tem ciclo de vida separado e não foi modificada por esta checklist customizada.
