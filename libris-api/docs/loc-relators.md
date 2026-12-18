# Vocabulário LOC Relators

O `loc-relators` oferece os papéis de contribuição usados por agentes em
contribuições BIBFRAME. O perfil de obra referencia-o em `contributions.roles`
(`lookup.kind = vocabulary`, `lookup.id = loc-relators`). O template
`work-monograph/1.0.0` liga esse campo ao componente genérico
`vocabulary-autocomplete`. As seleções persistidas no documento são URIs
completas, não códigos ou labels.

## Edição distribuída

| Propriedade | Valor verificado no arquivo disponível |
|---|---|
| Arquivo | `cataloging_profiles/vocabularies/relators.madsrdf.ttl` |
| Formato | Turtle, MADS/RDF |
| URI do esquema | `http://id.loc.gov/vocabulary/relators` |
| Identificador local | `loc-relators` |
| Versão local Libris | `1.0.0` (não é uma versão oficial LOC) |
| Label local | `Papéis de contribuição` |
| SHA-256 | `ddbd51e207bf064ad30fb3440df8106400e33723d6df93a98bad88aaf68df42f` |
| Conceitos interpretados | 271: 268 ativos, 3 descontinuados |
| Idiomas RDF | `und` (labels sem tag de idioma) |
| Avisos do importador | Nenhum |

A URL de bulk export esperada é
`https://id.loc.gov/download/vocabulary/relators.madsrdf.ttl.gz`. O arquivo
local existente é Turtle LOC/MADS-RDF e seu conteúdo foi lido com RDFLib, mas
a fonte não pôde ser reconfirmada neste ambiente: a requisição HTTPS recebeu
HTTP 403 (desafio Cloudflare). A data original de obtenção não está registrada;
portanto, não se atribui uma data de obtenção. A data de modificação local do
arquivo não comprova quando nem de onde ele foi baixado.

Os labels do arquivo não estão marcados como `en`: todos aparecem como `und`.
Não há labels `pt`, `pt-BR` ou `en` nesta edição. A política atual do endpoint
seleciona primeiro idioma exato, depois idioma-base e, por fim, o primeiro
idioma disponível; portanto, `lang=pt-BR` retorna o label em `und`, e
`label_lang` informa `und`. Não há tradução ou busca por equivalentes em
português: uma busca por `autor` não deve ser esperada; use, por exemplo,
`author`. A busca textual cobre código, labels preferenciais e alternativos,
sem distinção de maiúsculas/minúsculas.

| Código | URI preservada | Label (und) | Estado |
|---|---|---|---|
| `aut` | `http://id.loc.gov/vocabulary/relators/aut` | Author | active |
| `edt` | `http://id.loc.gov/vocabulary/relators/edt` | Editor | active |
| `trl` | `http://id.loc.gov/vocabulary/relators/trl` | Translator | active |
| `ill` | `http://id.loc.gov/vocabulary/relators/ill` | Illustrator | active |
| `ctb` | `http://id.loc.gov/vocabulary/relators/ctb` | Contributor | active |
| `pbl` | `http://id.loc.gov/vocabulary/relators/pbl` | Publisher | active |

## Importar localmente

Execute na pasta `libris-api`, com a `.venv`/uv do projeto e banco PostgreSQL
de desenvolvimento migrado configurado. O dry-run não acessa nem altera o
banco:

```sh
uv run python -m api.cataloging.vocabularies.import_vocabulary \
  cataloging_profiles/vocabularies/relators.madsrdf.ttl \
  --vocabulary-id loc-relators --version 1.0.0 \
  --label "Papéis de contribuição" \
  --scheme-uri http://id.loc.gov/vocabulary/relators \
  --source-uri https://id.loc.gov/download/vocabulary/relators.madsrdf.ttl.gz \
  --dry-run
```

Remova `--dry-run` para importar e execute o mesmo comando novamente para
confirmar idempotência (a saída deverá ser `Versão já importada.`). A mesma
versão e checksum não duplicam registros. A mesma versão com checksum
diferente é rejeitada: não altere/trunque dados para contornar isso; valide a
fonte e registre a edição como uma nova versão local. Cada importação é
transacional e a criação concorrente é serializada pelo advisory lock.

## Docker Compose

O serviço da API é `api` no `docker-compose.yaml`; o Dockerfile copia
`cataloging_profiles` para `/app/cataloging_profiles`. Após adicionar ou trocar
um arquivo distribuído, reconstrua e recrie somente o serviço da API. Isso
preserva o volume do banco:

```sh
docker compose build api
docker compose up -d --no-deps api
docker compose exec api test -s /app/cataloging_profiles/vocabularies/relators.madsrdf.ttl
```

Dry-run no container:

```sh
docker compose exec api python -m api.cataloging.vocabularies.import_vocabulary \
  /app/cataloging_profiles/vocabularies/relators.madsrdf.ttl \
  --vocabulary-id loc-relators --version 1.0.0 \
  --label "Papéis de contribuição" \
  --scheme-uri http://id.loc.gov/vocabulary/relators \
  --source-uri https://id.loc.gov/download/vocabulary/relators.madsrdf.ttl.gz \
  --dry-run
```

Remova `--dry-run` para importar; repita sem `--dry-run` para conferir
idempotência. A importação não acontece no startup e não depende de internet
no container.

## Consultar

Os endpoints são os genéricos de vocabulários (não existe endpoint de
relators dedicado):

```sh
curl --get 'http://localhost:8000/vocabularies/loc-relators/concepts' \
  --data-urlencode 'version=1.0.0' --data-urlencode 'q=author' \
  --data-urlencode 'lang=pt-BR' --data-urlencode 'limit=20' --data-urlencode 'offset=0'
curl --get 'http://localhost:8000/vocabularies/loc-relators/concepts/resolve' \
  --data-urlencode 'version=1.0.0' \
  --data-urlencode 'uri=http://id.loc.gov/vocabulary/relators/aut' \
  --data-urlencode 'lang=pt-BR'
curl 'http://localhost:8000/vocabularies'
```

Exemplo Python com httpx:

```python
import httpx

base = "http://localhost:8000"
search = httpx.get(
    f"{base}/vocabularies/loc-relators/concepts",
    params={"version": "1.0.0", "q": "aut", "lang": "pt-BR", "limit": 20},
)
search.raise_for_status()
print(search.json()["items"])

uri = "http://id.loc.gov/vocabulary/relators/aut"
resolved = httpx.get(
    f"{base}/vocabularies/loc-relators/concepts/resolve",
    params={"version": "1.0.0", "uri": uri, "lang": "pt-BR"},
)
resolved.raise_for_status()
print(resolved.json())
```

Conceitos ativos aparecem na pesquisa; conceitos descontinuados permanecem
na edição importada e podem ser recuperados por URI no endpoint `resolve`, mas
não entram no autocomplete normal.

## Próximas edições

Obtenha a exportação MADS/RDF oficial, registre sua URL e data reais, valide
gzip, Turtle, esquema, contagens e checksum em dry-run e compare a edição com
a atualmente distribuída. Não sobrescreva uma versão já importada. Atribua
uma nova versão **local Libris** quando os bytes da fonte mudarem; preserve as
edições e os conceitos anteriores no banco. O caminho local e o ID podem
continuar os mesmos, mas `--version` deve identificar a nova edição.
