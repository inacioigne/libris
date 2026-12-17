# Pesquisa de agentes bibliográficos

`GET /authorities/agents` fornece uma listagem administrativa e resultados para autocomplete. Exige o mesmo Bearer autenticado e usuário ativo da criação. Autoridades são compartilhadas, portanto não há filtro por catalogador.

## Parâmetros

| Parâmetro | Descrição |
|---|---|
| `q` | Até 300 caracteres; nome autorizado, label variant/alternative/abbreviated ou identificador completo. Nomes ignoram acentos/caixa e aceitam termos em qualquer ordem, desde que no mesmo label. `%` e `_` são literais. |
| `class_uri` | URI absoluta, igualdade exata. |
| `profile_id` | Igualdade exata; profile válido mas inexistente retorna lista vazia. |
| `scheme`, `identifier` | Devem ser enviados juntos; esquema casefold e identificador exato segundo o normalizador existente. |
| `status` | `active` (padrão), `inactive` ou `all`. |
| `limit` | 20 por padrão, entre 1 e 100. |
| `offset` | 0 por padrão, não negativo. |

Filtros são AND. Uma query contendo `q` e `scheme`/`identifier` exige ambos. Sem busca, ordenação é `normalized_preferred_label`, UUID. Com busca, ordena identificador exato, label preferido exato, variante exata, prefixos, depois trecho/termos; empates usam nome normalizado e UUID. `matched_label` apresenta o label original que casou (`preferred_label` ou forma variante). `matched_identifier` preserva scheme/value apresentados na gravação.

Resposta compacta: `items`, `total` antes de paginação, `limit`, `offset`. Cada UUID aparece uma vez; total e página usam a mesma classificação/filtragem.

## Exemplos

```sh
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?q=jose%20silva'
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?q=José%20da%20Silva'
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?q=INPA'
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?scheme=orcid&identifier=0000-0002-1825-0097'
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?class_uri=http%3A%2F%2Fid.loc.gov%2Fontologies%2Fbibframe%2FPerson&profile_id=agent-person'
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?class_uri=http%3A%2F%2Fid.loc.gov%2Fontologies%2Fbibframe%2FOrganization&profile_id=agent-organization'
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?status=inactive&limit=20&offset=0'
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?limit=20&offset=20'
curl -H "Authorization: Bearer $LIBRIS_TOKEN" 'http://localhost:8000/authorities/agents?q=nome-inexistente'
```

```python
import os
import httpx

response = httpx.get(
    "http://localhost:8000/authorities/agents",
    params={"q": "jose silva", "status": "all", "limit": 20},
    headers={"Authorization": f"Bearer {os.environ['LIBRIS_TOKEN']}"},
    timeout=10,
)
response.raise_for_status()
print(response.json())
```

Exemplo vazio: `{"items": [], "total": 0, "limit": 20, "offset": 0}`.

## Persistência e implantação

Migration `0016` adiciona `authorities.normalized_preferred_label`, faz backfill em lotes preservando nomes e instala índices GIN `gin_trgm_ops` sobre o nome normalizado preferido e labels. A normalização é NFKD + casefold + remoção de marcas combinantes e colapso de whitespace, idêntica a `normalize_label`. ORM recalcula o campo em criação/atualização. Escritas fora do ORM (SQL direto, ETL) devem preencher o campo com a mesma regra; não há trigger no banco. Dados legados cujo nome normalizado fique vazio abortam a migration, sem alterar o original.

`pg_trgm` é requisito da migration. Se o usuário da aplicação/migration não puder criar extensões, provisionar previamente no banco com uma role autorizada (`CREATE EXTENSION IF NOT EXISTS pg_trgm;`) e executar `uv run alembic upgrade head` em `libris-api`. A migration é transacional no PostgreSQL; falha de extensão não deixa estado parcial. Downgrade remove índices e coluna, nunca a extensão compartilhada.

```sh
docker compose exec api uv run alembic current
docker compose exec api uv run alembic upgrade head
```

Os índices trigram aceleram predicados de trecho (`LIKE '%termo%'`); não se declara ganho sem medição com volume real. Índices de identificadores existentes continuam atendendo comparações exatas.
