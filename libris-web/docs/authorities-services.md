# Serviços de autoridades

Importe [service.ts](../lib/authorities/service.ts) somente no servidor (Server
Components, Server Actions ou outros módulos de servidor). O [cliente
central](../lib/api/client.ts) usa a sessão autenticada, sem cache e sem seguir
redirecionamentos. Não passe tokens ou AbortSignal pela fronteira de uma ação.
As consultas aceitam um último argumento opcional `{ signal }` local à chamada.

[types.ts](../lib/authorities/types.ts) pode ser importado com `import type`.
Mantém snake_case, datas como texto e content como JsonObject. Conforme os
[schemas](../../libris-api/src/api/cataloging/authorities/schemas.py) e o
[router](../../libris-api/src/api/cataloging/authorities/router.py), status e
label_type de resposta são strings abertas. Os filtros admitem active (padrão),
inactive ou all. Na criação, label_type é variant, alternative ou abbreviated.
Esquemas, classes e perfis não são enumerações fechadas.

Cada operação retorna uma Promise de [ApiResult](../lib/api/types.ts).
Base: `/authorities/agents`. Leia data, statusCode, etag e location no ramo ok.

| Operação | HTTP relativo à base | data em sucesso |
|---|---|---|
| searchAgents(params?, options?) | GET | AgentSearchResult, na ordem da API |
| getAgent(id, options?) | GET /{id} | AgentDetail, com ETag nos metadados |
| resolveAgents(ids, options?) | POST /resolve | AgentResolveResponse |
| createAgent(payload) | POST | AgentCreated (201, Location e ETag) |
| updateAgent(id, payload, etag) | PUT /{id} | void (204, data undefined, etag null) |
| matchAgents(payload, options?) | POST /matches | AgentMatchResult |

## Consultas e criação

Exemplos em módulo de servidor. As duas criações são alternativas independentes.

```ts
import {
  searchAgents, getAgent, resolveAgents, createAgent, matchAgents, updateAgent,
} from "@/lib/authorities/service";
import { getAgentErrorDetail, getAgentValidationIssues } from "@/lib/authorities/errors";
import type { ApiResult } from "@/lib/api/types";

const porNome = () => searchAgents({ q: "José da Silva", limit: 20, offset: 0 });
const porOrcid = () => searchAgents({ scheme: "orcid", identifier: "0000-0002-1825-0097" });
const consultar = (id: string) => getAgent(id);
const resolver = (ids: readonly string[]) => resolveAgents(ids);

const perfil = { profile_id: "agent-person", profile_version: "1.0.0" };
const criarRapido = () => createAgent({
  ...perfil, data: { preferred_label: "Silva, Maria da" },
});
const criarCompleto = () => createAgent({
  ...perfil,
  data: {
    preferred_label: "Silva, Maria da", sort_label: "Silva, Maria",
    content: { given_name: "Maria", family_name: "Silva", birth_date: "1980" },
    labels: [{ label: "Maria da Silva", label_type: "variant", language: "pt-BR" }],
    identifiers: [{ scheme: "local", value: "AGENT-0001" }],
  },
});
const conferir = () => matchAgents({
  ...perfil, data: { preferred_label: "Silva, Maria da" }, limit: 10,
});
```

Sem parâmetros, searchAgents lista a primeira página. scheme e identifier vão
juntos. UUID inválido em GET individual ou PUT resulta em not_found local.
Uma pesquisa vazia é ok com items vazio, não um 404.

A resolução encaminha a lista inteira, inclusive repetições, em uma chamada.
A API limita a entrada a 100 UUIDs antes de deduplicar pela primeira ocorrência.
Inativos permanecem em items com status inactive. Apenas missing_ids indica
ausências; falhas de transporte ou 422 não permitem concluir que faltem agentes.

## Edição com concorrência otimista

O exemplo usa os imports anteriores. O callback recebe a consulta antes da
escrita para que o consumidor decida como tratar os candidatos. Não se calcula
revisão nem se substitui a versão histórica. Para legados sem vínculo, o
consumidor deve tratar a ausência de profile separadamente.

```ts
import type { AgentMatchResult } from "@/lib/authorities/types";

async function editar(id: string, nome: string, prosseguir: (r: AgentMatchResult) => boolean) {
  const atual = await getAgent(id);
  if (atual.status !== "ok") return atual;
  const { profile_id, profile_version, data } = atual.data;
  if (!profile_id || !profile_version || !atual.etag) {
    return { etapa: "sem_vinculo_ou_etag" } as const;
  }
  const payload = { profile_id, profile_version, data: { ...data, preferred_label: nome } };
  const candidatos = await matchAgents({ ...payload, exclude_id: id });
  if (candidatos.status !== "ok") return candidatos;
  if (!prosseguir(candidatos.data)) return { etapa: "revisao", candidatos: candidatos.data };

  const salvo = await updateAgent(id, payload, atual.etag);
  if (salvo.status === "precondition_failed") {
    return { etapa: "reconciliar", rascunho: payload, falha: salvo } as const;
  }
  if (salvo.status !== "ok") return salvo;
  return getAgent(id); // nova representação e nova tag após 204
}
```

Em uma edição entre requisições, guarde o ETag da leitura que originou o
rascunho. Envie-o literalmente em If-Match (ex.: `"3"`), nunca um curinga.
PUT substitui os cinco campos: null em sort_label, {} em content e listas
vazias limpam valores. Nenhuma operação repete a escrita automaticamente.

Matches aceita itens incompletos, mas requer ao menos um nome, variante ou
identificador completo utilizável. limit vai de 1 a 50 (padrão 10). Leia
has_more, has_matches, has_conflicts, level, blocking e reasons sem recalcular.
Mesmo conflict é consultivo em HTTP 200; não equivale a uma escrita com 409.

## Falhas e campos

[errors.ts](../lib/authorities/errors.ts) valida o detail já extraído. Não
converte JSON Pointer em caminho do formulário. O cliente limita strings a
1.000 caracteres, listas a 50 elementos e profundidade a 4. Para detail textual,
listas Pydantic (type, loc, msg), corpo ausente ou formato inesperado, os
helpers não inventam erros de campo; consulte o resultado original sanitizado.

```ts
function erros(resultado: ApiResult<unknown>) {
  return {
    codigo: getAgentErrorDetail(resultado)?.code,
    campos: getAgentValidationIssues(resultado).map(({ field, message }) => ({
      ponteiro: field, mensagem: message,
    })),
  };
}
```

401 unauthenticated, 403 forbidden, 404 not_found, 409 conflict (domínio),
412 precondition_failed (revisão divergente ou tag fraca), 422 validation_error
e 428 precondition_required (sem header) são distintos. Tag malformada gera
400 com status error, reason http e detail opcional. Em error, diferencie
também network, timeout, aborted, invalid_response e configuration.
