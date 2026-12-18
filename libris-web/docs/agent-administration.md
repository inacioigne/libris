# Administração de autoridades de agentes

A seção **Autoridades** é independente da catalogação bibliográfica. Ela usa
o layout e a sessão administrativa existentes. Nenhuma operação cria ou
publica workspaces.

## Rotas

| Rota | Operação |
| --- | --- |
| `/admin/authority` | Pesquisa e listagem paginada |
| `/admin/authority/new` | Seleção de Pessoa ou Organização |
| `/admin/authority/new/[type]` | Cadastro completo (`person` ou `organization`) |
| `/admin/authority/[agentId]` | Detalhes por UUID |
| `/admin/authority/[agentId]/edit` | Edição da revisão carregada |

A listagem chama [searchAgents](../lib/authorities/service.ts) no servidor,
sem consulta por linha. Os filtros e a paginação estão na URL; por padrão,
incluem ativas e inativas. `q` pesquisa nomes e identificadores; a pesquisa
exata requer `scheme` e `identifier` juntos.

## Formulários e persistência

O [mapeamento](../lib/authorities/admin.ts) seleciona `person-default` /
`agent-person` ou `organization-default` / `agent-organization`. O
[carregador](../lib/authorities/admin-forms.ts) usa os endpoints de schema,
confere as versões explicitamente compatíveis (hoje, 1.0.0) e resolve o
template com o profile. Não há fallback para uma versão mais nova. Os
templates rápidos continuam exclusivos da catalogação bibliográfica.

[AgentForm](../components/admin/authorities/AgentForm.tsx) usa React Hook Form
e os renderizadores compartilhados em cadastro, edição e leitura.
A [serialização](../lib/authorities/admin-serialization.ts) parte do
documento completo, não só dos controles renderizados. Valores opcionais em
branco são tratados como ausência; a atualização sempre envia todos os
cinco campos do contrato, inclusive `sort_label: null`, `content: {}`,
`labels: []` ou `identifiers: []` quando aplicável.

A [Server Action](../app/admin/authority/actions.ts) chama os serviços
autenticados já existentes. Antes de escrever, consulta `matchAgents()`
(com `exclude_id` na edição). Conflitos bloqueantes impedem a escrita;
correspondências consultivas exigem confirmação. A confirmação está vinculada
ao documento, ao alvo de edição e aos candidatos retornados. Ao confirmar,
a ação verifica novamente a resposta da API. A persistência continua
sujeita a conflitos de identificador (`409`). Em caso de falha de
comunicação na gravação, consulte o registro antes de tentar novamente.

Na criação, `createAgent()` retorna o UUID gerado pela API e o navegador
abre os detalhes. Na edição, `updateAgent()` envia o ETag original com
aspas no `If-Match`; depois do `204`, a ação executa um novo GET e
atualiza a navegação. Em `412`, os valores permanecem no formulário e o
catalogador pode confirmar o descarte para recarregar. Os erros `422`
são associados aos controles a partir dos JSON Pointers da API.

Autoridades inativas são consultáveis, mas não editáveis. Registros legados
sem profile, ou sem template compatível, exibem os dados retornados pela
API em texto escapado e não podem ser alterados neste fluxo. A mudança do
nome autorizado não altera o UUID; os workspaces continuam armazenando e
resolvendo suas referências como antes.

## Validação

Execute em `libris-web`:

```sh
npm run typecheck
npm run lint
npm run test:agent-admin
npm run test:api
npm run test:authority-field
npm run test:agent-quick-create
npm run build
```

Com API e sessão locais ativas, abra **Autoridades → Nova autoridade**,
cadastre uma pessoa e uma organização com formas variantes e identificadores
repetidos em linhas distintas. Pesquise por variante e por identificador exato,
aplique os filtros e navegue com Voltar/Avançar. Abra os detalhes, edite o
nome ou remova uma ocorrência e confirme que a revisão mudou, mas não o
UUID. Para verificar concorrência, abra a mesma edição em duas abas, salve
pela primeira e tente salvar pela segunda. Para verificar duplicidade,
tente cadastrar um homônimo e, separadamente, reutilizar um identificador global.
