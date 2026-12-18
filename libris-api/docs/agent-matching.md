# Correspondências de agentes

`POST /authorities/agents/matches` é uma consulta autenticada e somente leitura. Recebe `profile_id`, `profile_version`, `data` parcial, `exclude_id` opcional e `limit` (1–50, padrão 10). Rejeita propriedades extras, campos/tipos inválidos e documentos sem nome autorizado, forma variante ou identificador completo utilizável. Campos não preenchidos não contam como evidência; ocorrências incompletas de identificador são ignoradas. O profile determina a classe semântica.

`conflict`/`blocking=true` significa identificador global coincidente (ORCID, VIAF, ISNI, LCCN, Wikidata, Lattes ou ROR), incluindo autoridades inativas e de outra classe/tipo; apenas escrita efetiva rejeita com 409. `high` exige nome autorizado igual e mesma data textual não vazia de nascimento/fundação; `possible` inclui nomes/variantes iguais ou nome aproximado. Igualdade ignora acentos/caixa. Datas parciais permanecem textuais e não são completadas. Divergência de datas não eleva o nome a `high`. Nomes só correspondem entre classes iguais; homônimos nunca bloqueiam. Não há percentuais nem merge automático.

Os candidatos textuais são limitados no banco; conflitos são pesquisados independentemente desse limite. Ordenação: conflito, high, possible; exatos primeiro, similaridade depois, nome e UUID. `has_conflicts` considera todo conflito localizado, não só itens exibidos. `has_more` indica candidatos além do limite. A resposta não contém documento catalográfico nem identificadores dos candidatos.

A migration 0016 tenta `CREATE EXTENSION IF NOT EXISTS pg_trgm` (pode exigir provisionamento/privilégios) e cria GIN `gin_trgm_ops`. Com a extensão instalada, nomes com pelo menos cinco caracteres usam o operador indexável `%` e `similarity >= 0.75`; sem extensão, só igualdade exata está disponível. A extensão não é instalada em requisições.

```python
import os
import httpx

headers = {"Authorization": f"Bearer {os.environ['LIBRIS_ACCESS_TOKEN']}"}
with httpx.Client(base_url="https://libris.example/api", headers=headers) as client:
    result = client.post("/authorities/agents/matches", json={
        "profile_id": "agent-person", "profile_version": "1.0.0",
        "data": {"preferred_label": "Silva, Maria da", "content": {"birth_date": "1980"},
                 "identifiers": [{"scheme": "orcid", "value": "0000-0002-1825-0097"}]},
        "limit": 10,
    })
    result.raise_for_status()
    print(result.json())
```
