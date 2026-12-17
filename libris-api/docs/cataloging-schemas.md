# Profiles e templates por entidade

As definições ficam em `cataloging_profiles/{entity_type}/{profiles|templates}/{id}/{version}.json`. Os tipos suportados são `work`, `instance`, `item` e `agent`; `entity_type` identifica a categoria catalográfica, enquanto `class_uri` identifica a classe semântica da ontologia (por exemplo, `agent` pode usar classes Person ou Organization).

Profiles definem semântica, propriedades, cardinalidade e constraints. Templates definem apresentação, seções, componentes e binds. Vários templates podem apontar para a mesma versão exata de profile.

IDs são globais por tipo de definição e devem ser únicos; versões seguem `major.minor.patch` e o arquivo chama-se `{version}.json`. Uma consulta sem versão escolhe a maior versão numericamente; uma consulta com versão exige correspondência exata. Colisões de `(kind, id, version)` causam erro explícito.

Para adicionar uma definição, crie a pasta do ID e um arquivo versionado, com `id`, `version` e `entity_type` correspondentes. Exemplo futuro (ilustrativo, não instalado): `agent/profiles/agent-person/1.0.0.json`, com `entity_type: "agent"` e `class_uri` de BIBFRAME Person. Templates são arquivos independentes em `agent/templates/{id}/{version}.json`.

Consulte `/schema/profiles?entity_type=agent` e `/schema/templates?entity_type=agent`. Os endpoints globais permanecem disponíveis.

Profiles são importados no PostgreSQL por `uv run python -m api.cataloging.schema.import_profile <arquivo-ou-diretório>`. Também se pode executar `--entity-type agent`, `--entity-type work` ou `--all` sem caminho. Diretórios raiz e `profiles` importam somente arquivos sob o layout de profiles; templates e vocabulários não são importados. O lote usa uma única transação.

`LIBRIS_CATALOGING_ROOT` configura a raiz multi-entidade. Sem ela, a raiz do repositório é usada. `LIBRIS_CATALOGING_DIR` e `LIBRIS_TEMPLATES_DIR` são compatíveis como configurações legadas de work; elas não substituem os diretórios das demais entidades. O template histórico `monograph` permanece como alias de work; `work-monograph` é a definição canônica atual.

## Profiles e templates de agentes

Estão disponíveis os profiles `agent-person@1.0.0` (classe BIBFRAME `Person`) e `agent-organization@1.0.0` (classe `Organization`). Cada um possui um formulário completo (`person-default`, `organization-default`) e um compacto (`person-quick`, `organization-quick`). Os rápidos são subconjuntos e permitem criar a ficha mínima somente com `preferred_label`; a classe é definida pelo profile, não é campo do formulário.

Os templates usam grupos repetíveis apenas para `labels` e `identifiers`; `content` é um objeto único. O comando mantém `preferred_label`, `sort_label`, `labels` e `identifiers` na raiz, com dados biográficos/institucionais em `content`. Formas variantes aceitam `variant`, `alternative` e `abbreviated`; os esquemas de identificador são orcid, viaf, isni, lccn, wikidata, lattes e ror, sem obrigatoriedade de qualquer um. O domínio canonicaliza `scheme` em minúsculas. Siglas são `labels` com `label_type: abbreviated`, sem duplicação em `content`.

| Caminho JSON Pointer | Label | property_uri | value_type / cardinalidade | Destino e observação |
|---|---|---|---|---|
| `/preferred_label` | Nome autorizado | `skos:prefLabel` | literal, 1 | Raiz relacional; obrigatório. |
| `/sort_label` | Nome para ordenação | `urn:libris:cataloging:sortLabel` | literal, 0..1 | Coluna `agents.sort_label`; propriedade local interna. |
| `/labels` | Formas variantes | `urn:libris:cataloging:labels` | resource, 0..* | Relação `authority_labels`; transformação futura para RDF. |
| `/labels/label` | Nome variante | `skos:altLabel` | literal, 1 por ocorrência | Armazenado na relação de labels. |
| `/labels/label_type` | Tipo | `urn:libris:cataloging:labelType` | literal, 1 por ocorrência | Metadado local `variant`, `alternative` ou `abbreviated`. |
| `/labels/language` | Idioma | `urn:libris:cataloging:language` | literal, 0..1 | String de idioma da relação. |
| `/identifiers` | Identificadores externos | `urn:libris:cataloging:identifiers` | resource, 0..* | Relação `authority_identifiers`; estrutura não é exportada diretamente. |
| `/identifiers/scheme` | Esquema | `urn:libris:cataloging:identifierScheme` | literal, 1 | Metadado local, normalizado para minúsculas pelo domínio. |
| `/identifiers/value` | Valor | `bf:identifierValue` | literal, 1 | Relação de identificadores. |
| `/identifiers/uri` | URI | `urn:libris:cataloging:identifierUri` | literal, 0..1 | Coluna relacional `uri`; transformação futura. |
| `/content` | Dados específicos | `urn:libris:cataloging:content` | resource, 0..1 | Objeto JSON persistido em `agents.content`. |
| `/content/given_name`, `/content/family_name` | Prenomes, Sobrenome | `schema:givenName`, `schema:familyName` | literal, 0..1 | Texto no objeto JSON; exportável após mapeamento do nó. |
| `/content/birth_date`, `/content/death_date` | Datas biográficas | `urn:libris:cataloging:birthDate`, `...:deathDate` | literal, 0..1 | Strings permitem ano, ano-mês ou data completa. |
| `/content/nationality`, `/content/occupation`, `/content/affiliation` | Dados de pessoa | `urn:libris:cataloging:*Text` | literal, 0..* | Valores textuais locais, não referências a recursos. |
| `/content/birth_place`, `/content/death_place` | Localidades de pessoa | `urn:libris:cataloging:*PlaceText` | literal, 0..1 | Texto local, sem afirmar relação RDF. |
| `/content/organization_type`, `/content/locality`, `/content/country` | Dados institucionais | `urn:libris:cataloging:*Text` | literal, 0..1 | Texto local. |
| `/content/foundation_date`, `/content/dissolution_date` | Datas institucionais | `urn:libris:cataloging:*Date` | literal, 0..1 | Strings de precisão variável. |
| `/content/website` | Endereço eletrônico | `schema:url` | literal, 0..1 | URI textual em `content`. |
| `/content/biographical_note`, `/content/historical_note` | Notas | `dcterms:description` | literal, 0..1 | Conteúdo JSON, requer mapeamento para exportação. |
| `/content/sources` | Fontes consultadas | `dcterms:source` | literal, 0..* | Textos no objeto JSON. |

O namespace `urn:libris:cataloging:` é interno e provisório, não uma ontologia publicada. Ele evita atribuir significado externo incorreto a strings onde Schema.org ou BIBFRAME esperariam uma relação/recurso. Na exportação RDF futura, content, identificadores relacionais e campos textuais locais exigirão transformação explícita. As datas são strings para preservar `1839`, `1839-06` e `1839-06-21`; futuramente poderá ser avaliado EDTF para datas incertas/aproximadas/intervalos, sem suporte EDTF nesta versão.

Exemplo de pessoa: `{"preferred_label":"Pessoa Exemplo","content":{"birth_date":"1839"},"labels":[],"identifiers":[]}`. Exemplo de organização: `{"preferred_label":"Instituto Nacional de Pesquisas da Amazônia","content":{},"labels":[{"label":"INPA","label_type":"abbreviated","language":"pt-BR"}],"identifiers":[{"scheme":"ror","value":"01abcde12"}]}`. O frontend pode iniciar opcionais como strings vazias; uma futura submissão deverá converter valores vazios para ausência/`None` quando necessário. Esse saneamento não está implementado.

Consulte `/schema/profiles?entity_type=agent`, `/schema/templates?entity_type=agent`, `/schema/profiles/agent-person/versions/1.0.0` e `/schema/templates/person-default/versions/1.0.0` (mesma forma para organização e cadastro rápido). Após migrations, importe com `uv run python -m api.cataloging.schema.import_profile --entity-type agent`; templates não são importados. O resolver atual não aplica defaults ocultos. Relações entre agentes, validação de datas, persistência HTTP, exportação RDF e regras adicionais de publicação dependem de etapas futuras, especialmente etapa 5.
