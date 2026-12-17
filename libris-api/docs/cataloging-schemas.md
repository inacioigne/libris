# Profiles e templates por entidade

As definições ficam em `cataloging_profiles/{entity_type}/{profiles|templates}/{id}/{version}.json`. Os tipos suportados são `work`, `instance`, `item` e `agent`; `entity_type` identifica a categoria catalográfica, enquanto `class_uri` identifica a classe semântica da ontologia (por exemplo, `agent` pode usar classes Person ou Organization).

Profiles definem semântica, propriedades, cardinalidade e constraints. Templates definem apresentação, seções, componentes e binds. Vários templates podem apontar para a mesma versão exata de profile.

IDs são globais por tipo de definição e devem ser únicos; versões seguem `major.minor.patch` e o arquivo chama-se `{version}.json`. Uma consulta sem versão escolhe a maior versão numericamente; uma consulta com versão exige correspondência exata. Colisões de `(kind, id, version)` causam erro explícito.

Para adicionar uma definição, crie a pasta do ID e um arquivo versionado, com `id`, `version` e `entity_type` correspondentes. Exemplo futuro (ilustrativo, não instalado): `agent/profiles/agent-person/1.0.0.json`, com `entity_type: "agent"` e `class_uri` de BIBFRAME Person. Templates são arquivos independentes em `agent/templates/{id}/{version}.json`.

Consulte `/schema/profiles?entity_type=agent` e `/schema/templates?entity_type=agent`. Os endpoints globais permanecem disponíveis.

Profiles são importados no PostgreSQL por `uv run python -m api.cataloging.schema.import_profile <arquivo-ou-diretório>`. Também se pode executar `--entity-type agent`, `--entity-type work` ou `--all` sem caminho. Diretórios raiz e `profiles` importam somente arquivos sob o layout de profiles; templates e vocabulários não são importados. O lote usa uma única transação.

`LIBRIS_CATALOGING_ROOT` configura a raiz multi-entidade. Sem ela, a raiz do repositório é usada. `LIBRIS_CATALOGING_DIR` e `LIBRIS_TEMPLATES_DIR` são compatíveis como configurações legadas de work; elas não substituem os diretórios das demais entidades. O template histórico `monograph` permanece como alias de work; `work-monograph` é a definição canônica atual.
