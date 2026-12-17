# Consulta e resolução de agentes

Os endpoints abaixo usam Bearer authentication e tratam autoridades como registros compartilhados entre catalogadores.
O GET individual retorna o documento catalográfico armazenado, inclusive para agentes inativos e agentes legados sem
profile vinculado. A leitura não infere profiles, valida novamente o documento nem altera revisão ou timestamps.

## Consulta individual

`GET /authorities/agents/{agent_id}` retorna `AgentDetail`. O documento fica em `data`, compatível com a estrutura
`data` usada na criação. `profile_id` e `profile_version` refletem o vínculo persistido (podem ser `null` nos legados).
O header `ETag` contém a revisão atual entre aspas (por exemplo, `"3"`); `current_revision` no corpo tem o mesmo valor.
Agentes inativos são retornados com `status: "inactive"`, sem reativação.

```sh
curl --fail-with-body \
  -H "Authorization: Bearer $LIBRIS_ACCESS_TOKEN" \
  "${LIBRIS_API_URL}/authorities/agents/550e8400-e29b-41d4-a716-446655440000"
```

Exemplo reduzido:

```json
{
  "id": "550e8400-e29b-41d4-a716-446655440000",
  "type": "agent",
  "class_uri": "http://id.loc.gov/ontologies/bibframe/Person",
  "profile_id": "agent-person",
  "profile_version": "1.0.0",
  "status": "active",
  "current_revision": 3,
  "data": {
    "preferred_label": "Silva, Maria da",
    "sort_label": "Silva, Maria",
    "content": {"given_name": "Maria", "family_name": "Silva"},
    "labels": [{"label": "Maria da Silva", "label_type": "variant", "language": "pt-BR"}],
    "identifiers": [{"scheme": "local", "value": "AGENT-0001", "uri": null}]
  },
  "created_at": "2026-12-17T18:00:00Z",
  "updated_at": "2026-12-17T18:00:00Z"
}
```

Cadastros mínimos retornam `content: {}`, `labels: []`, `identifiers: []` e `sort_label: null` quando esses forem os
valores persistidos. Agentes legados retornam `profile_id` e `profile_version` nulos. Uma organização mantém a sigla
em `data.labels`, com o tipo persistido (normalmente `abbreviated`). UUID inválido resulta em 422; agente inexistente
ou autoridade de outro tipo resulta em 404 `authority_not_found`.

## Resolução em lote

`POST /authorities/agents/resolve` é exclusivamente de leitura: não cria registros, não muda estado/revisão/timestamps.
O body requer `ids`, um array de UUIDs locais com no máximo 100 elementos antes da deduplicação. UUIDs repetidos são
resolvidos uma única vez e preservam a ordem da primeira ocorrência. Pessoas e organizações, inclusive inativas,
aparecem em `items`; UUIDs inexistentes ou de outra classe aparecem em `missing_ids`. Ambos os arrays mantêm a ordem
original deduplicada. A lista vazia retorna arrays vazios sem consultar agentes. Para mais de 100 UUIDs, divida em lotes.

```sh
curl --fail-with-body -X POST \
  -H "Authorization: Bearer $LIBRIS_ACCESS_TOKEN" \
  -H 'Content-Type: application/json' \
  -d '{"ids":["550e8400-e29b-41d4-a716-446655440000","550e8400-e29b-41d4-a716-446655440001"]}' \
  "${LIBRIS_API_URL}/authorities/agents/resolve"
```

```json
{
  "items": [
    {"id": "550e8400-e29b-41d4-a716-446655440000", "preferred_label": "Silva, Maria da", "class_uri": "http://id.loc.gov/ontologies/bibframe/Person", "status": "active"}
  ],
  "missing_ids": ["550e8400-e29b-41d4-a716-446655440001"]
}
```

Exemplo Python `httpx`, indexando respostas por UUID sem alterar a ordem de contribuições:

```python
import os
import httpx

api_url = os.environ["LIBRIS_API_URL"]
token = os.environ["LIBRIS_ACCESS_TOKEN"]
contributions = [
    {"agent_id": "550e8400-e29b-41d4-a716-446655440000", "role": "author"},
    {"agent_id": "550e8400-e29b-41d4-a716-446655440001", "role": "editor"},
    {"agent_id": "550e8400-e29b-41d4-a716-446655440000", "role": "translator"},
]

ids = list(dict.fromkeys(item["agent_id"] for item in contributions))
with httpx.Client(base_url=api_url, headers={"Authorization": f"Bearer {token}"}) as client:
    resolved = client.post("/authorities/agents/resolve", json={"ids": ids})
    resolved.raise_for_status()
    result = resolved.json()

agents_by_id = {item["id"]: item for item in result["items"]}
ordered_contributions = [
    {**item, "agent": agents_by_id.get(item["agent_id"])} for item in contributions
]
missing_ids = result["missing_ids"]
```

Uma resposta parcialmente resolvida continua sendo HTTP 200. O consumidor deve apresentar aviso apropriado para
status `inactive` e decidir o tratamento de `missing_ids`; resolve não pesquisa nomes nem identificadores externos.
