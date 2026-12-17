# Criação de agentes

`POST /authorities/agents` cria pessoas e organizações autenticadas pelo mesmo fluxo. O Bearer token é validado por `get_current_user`, que provisiona/verifica a conta local ativa; `created_by_id` e `updated_by_id` recebem o UUID local. Os profiles precisam ter sido importados no PostgreSQL antes da chamada (`uv run python -m api.cataloging.schema.import_profile --entity-type agent`). A API nunca usa silenciosamente arquivos como fallback.

`profile_id` identifica o profile; `profile_version` escolhe uma versão exata publicada; `data` contém apenas propriedades declaradas nessa definição. `class_uri` é exclusivamente do servidor. A criação atende tanto templates rápidos quanto completos; template não faz parte do contrato de API.

```sh
cd libris-api
uv run alembic upgrade head
uv run python -m api.cataloging.schema.import_profile --entity-type agent
```

## Requisição e resposta

```json
{"profile_id":"agent-person","profile_version":"1.0.0","data":{"preferred_label":"Silva, Maria da"}}
```

```json
{"profile_id":"agent-organization","profile_version":"1.0.0","data":{"preferred_label":"Instituto Nacional de Pesquisas da Amazônia","labels":[{"label":"INPA","label_type":"abbreviated"}]}}
```

Resposta `201 Created` contém `id` (UUID), `type: agent`, `preferred_label`, `class_uri`, `status` e `current_revision`. Headers `Location: /authorities/agents/{id}` e `ETag: "{revision}"` identificam o recurso e revisão. `content` e metadados internos não são retornados.

```json
{"id":"550e8400-e29b-41d4-a716-446655440000","type":"agent","preferred_label":"Silva, Maria da","class_uri":"http://id.loc.gov/ontologies/bibframe/Person","status":"active","current_revision":1}
```

## Validação e erros

O envelope Pydantic proíbe propriedades extras e exige versão explícita. A definição persistida passa por validação estrutural e checagem de identidade, entidade e status publicado. O validador recursivo rejeita campos não declarados, aplica cardinalidades, obrigatoriedade de publicação, datatypes e constraints. Depois, a validação de domínio existente trata normalização, duplicatas e invariantes de authority. Erros do documento são `422` com JSON Pointer relativo a `/data`; metadados de profile indicam `/profile_id` ou `/profile_version`. Conflito de identificador global é `409`; falha interna é `500` genérico. Autenticação mantém respostas `401`, `403` e `503` existentes.

## Exemplo executável com httpx

Defina `LIBRIS_ACCESS_TOKEN` no ambiente; não coloque tokens no código.

```python
import os
import httpx

payload = {
    "profile_id": "agent-person",
    "profile_version": "1.0.0",
    "data": {"preferred_label": "Silva, Maria da"},
}
response = httpx.post(
    "http://localhost:8000/authorities/agents",
    json=payload,
    headers={"Authorization": f"Bearer {os.environ['LIBRIS_ACCESS_TOKEN']}"},
    timeout=10,
)
response.raise_for_status()
print(response.json(), response.headers["Location"], response.headers["ETag"])
```

Para organização, use `profile_id: "agent-organization"` e a versão exata `"1.0.0"`; o restante do exemplo é idêntico.

Os campos `agents.profile_id` e `agents.profile_version` formam vínculo composto restritivo a `cataloging_profile_versions`. Ambos permanecem nulos em agentes legados; downgrade da migration 0015 remove somente esses novos vínculos/colunas. Não execute downgrade em banco não descartável.
