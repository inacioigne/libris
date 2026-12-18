# Atualização integral de agentes

`PUT /authorities/agents/{agent_id}` substitui integralmente `data`, exige autenticação e o profile/version vinculados ao agente. A edição de registros legados sem vínculo de profile retorna 409; vinculação/migração será uma operação futura. Agentes inativos não podem ser atualizados.

O corpo deve conter `preferred_label`, `sort_label`, `content`, `labels` e `identifiers`. `sort_label` aceita `null`; `content: {}`, `labels: []` e `identifiers: []` são substituições explícitas. Omissões retornam 422. Campos protegidos e extras são recusados. Profile e versão não podem ser trocados.

Copie integralmente o ETag do GET para `If-Match`. Só é aceita uma entity-tag forte numérica positiva entre aspas. Ausência resulta 428; formato inválido 400; tag fraca ou revisão desatualizada 412. O serviço verifica a revisão sob `SELECT FOR UPDATE` na transação, então requisições concorrentes com a mesma revisão não sobrescrevem uma à outra. O 204 não contém ETag porque a persistência normaliza/transfigura a representação; faça GET para obter a nova revisão. Falha em qualquer etapa faz rollback completo.

```python
import os
import httpx

base = "https://libris.example/api"
headers = {"Authorization": f"Bearer {os.environ['LIBRIS_ACCESS_TOKEN']}"}
with httpx.Client(base_url=base, headers=headers) as client:
    current = client.get(f"/authorities/agents/{agent_id}")
    current.raise_for_status()
    etag = current.headers["ETag"]
    detail = current.json()
    body = {"profile_id": detail["profile_id"], "profile_version": detail["profile_version"],
            "data": {**detail["data"], "preferred_label": "Silva, Maria da"}}
    checked = client.post("/authorities/agents/matches", json={**body, "exclude_id": agent_id})
    checked.raise_for_status()  # correspondências são consultivas
    updated = client.put(f"/authorities/agents/{agent_id}", json=body, headers={"If-Match": etag})
    if updated.status_code == 412:
        raise RuntimeError("Registro mudou; recarregue antes de editar")
    updated.raise_for_status()  # 204 sem corpo e sem ETag
    fresh = client.get(f"/authorities/agents/{agent_id}")
    fresh.raise_for_status()
    new_etag = fresh.headers["ETag"]
```
