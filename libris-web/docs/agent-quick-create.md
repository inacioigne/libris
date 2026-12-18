# Cadastro rápido de agentes

Em um campo de autoridade editável, digite o nome e selecione **+ Cadastrar novo agente**.
A ação também está disponível se houver resultados ou se estiver substituindo uma autoridade.
Falhas da pesquisa são mostradas separadamente de pesquisas sem resultados.

O [Drawer](../components/admin/cataloging/authorities/AgentQuickCreateDrawer.tsx) abre como diálogo
modal nativo, com foco inicial no tipo. Escape e Cancelar fecham o diálogo, solicitando confirmação
se houver alterações não salvas. O foco retorna ao campo de origem. O termo pesquisado inicializa
apenas `preferred_label`. Ao trocar o tipo, o nome é preservado; alterações em outros campos exigem
confirmação antes de serem descartadas.

## Definições e formulário

A [configuração](../lib/authorities/quick-create.ts) associa Pessoa a `person-quick` / `agent-person`
e Organização a `organization-quick` / `agent-organization`. As quatro definições rápidas estão na
versão 1.0.0 nesta entrega. A [ação de carregamento](../components/admin/cataloging/authorities/quick-create-actions.ts)
busca a versão corrente do template pela API de schema e o profile na versão apontada pelo
template; `resolveTemplate()` combina as definições. A renderização passa por `SectionRenderer`,
`FieldRenderer`, `GroupRenderer`, `RepeatableFieldRenderer` e pelo registry existente.
O portal evita formulários HTML aninhados e o Drawer possui seu próprio React Hook Form.
O evento de submissão não chega ao formulário do workspace.

A [serialização compartilhada](../lib/forms/serialization.ts) transforma campos repetíveis
do React Hook Form sem alterar a forma dos grupos. A adaptação para autoridades omite
propriedades vazias, preservando objetos, arrays, zero e false. O payload possui somente
`profile_id`, `profile_version` e `data` do formulário de agente; a API valida o documento.

## Duplicidades e vínculo

1. Antes de criar, a Server Action chama `matchAgents(AgentMatchRequest)` via
   `POST /authorities/agents/matches`.
2. Um `AgentMatchResult` com candidatos não bloqueantes exige confirmação dos dados
   consultados; edições invalidam a confirmação. Conflitos bloqueiam a criação.
   Um candidato ativo pode ser vinculado sem criar outra autoridade.
3. A ação usa `createAgent(AgentCreateRequest)` em `POST /authorities/agents`.
   A API continua responsável pela validação e pelo conflito final (inclusive concorrente).
4. `AgentCreated` é compatível com `AgentReference`. O callback original do campo
   registra o nome no cache e grava apenas o UUID na linha de origem. Não há pesquisa
   adicional, salvamento de workspace ou publicação. A autoridade criada é independente
   e não é apagada se o rascunho bibliográfico for descartado.

Os serviços de autoridade executam no servidor com o cliente autenticado existente; o schema
usa seu contrato público, também acessado no servidor. Sessão expirada, falta de permissão,
conflito, validação e falhas de comunicação mantêm o diálogo aberto. Erros em ponteiros
`/data/…` são encaminhados ao campo correspondente e as mensagens também são exibidas na
área geral. Se o resultado da criação for incerto, não há retry automático: a próxima
tentativa começa por uma nova consulta de correspondências.

Para incluir outro tipo, disponibilize um profile de agente e um template rápido publicado
que referencie sua versão na API, registre o par e o rótulo na configuração e valide os
componentes de campo e o fluxo de correspondência. Não é necessário criar um formulário
específico por tipo.

Testes: `npm run test:agent-quick-create` e `npm run test:authority-field`.
