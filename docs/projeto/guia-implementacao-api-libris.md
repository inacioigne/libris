# Libris — guia de implementação da API de catalogação

## Escopo e instruções para o Codex

O Libris é um sistema integrado de gestão de bibliotecas de código aberto. A descrição bibliográfica adota o BIBFRAME, com obras, instâncias e exemplares, referências a autoridades e termos de vocabulários controlados. A stack prevista usa FastAPI, PostgreSQL e Elasticsearch. Neste ciclo, trabalhe na API, nas migrações e nos contratos de catalogação. Frontend e demais módulos ficam para ciclos futuros.

Antes de editar, leia o `AGENTS.md` aplicável, o `pyproject.toml`, o OpenAPI, as migrações e os testes do checkout. Localize as rotas, perfis, vocabulários e workspaces existentes. Adote o prefixo, a autenticação, os formatos de erro e as convenções de persistência do projeto. Os caminhos abaixo são relativos ao prefixo da API. Registre desvios entre o planejamento e o contrato atual.

## Fluxo

Pesquise por título, autoria ou ISBN. Selecione a obra e compare as instâncias existentes. O workspace pode reutilizar obra e instância ou descrever registros novos. O primeiro salvamento cria o workspace persistente. Os salvamentos seguintes mantêm o histórico de revisões. Valide e publique uma revisão salva. A publicação grava os registros e a busca os incorpora por indexação assíncrona.

Cubra três trajetórias: cadastrar exemplar de instância existente, descrever nova instância de obra existente e descrever nova obra. O catalogador pode salvar uma descrição incompleta e retomá-la pelo ID.

## Contratos previstos

| Método e caminho | Responsabilidade |
| --- | --- |
| `GET /works?q=...` | Retorna candidatos por título ou autoria, com ID, título e autoria. |
| `GET /works?isbn=...` | Busca ISBN normalizado e inclui as instâncias correspondentes. |
| `GET /works/{workId}` | Recupera a descrição da obra. |
| `GET /works/{workId}/instances` | Lista instâncias com edição, editora, ano, suporte e ISBN. |
| `GET /instances/{instanceId}` | Recupera a instância e identifica sua obra. |
| `GET /bibliographic/profile/work-default.v1.json` | Preserva a leitura do perfil atual onde este caminho já estiver disponível. |
| `GET /cataloging-profiles/{profileId}/versions/{version}` | Resolve a versão exata do perfil, conforme o suporte a perfis versionados avance. |
| `GET /bibliographic/vocabularies/{vocabulary}` | Recupera um vocabulário, como `loc-languages`. Preserve a URI selecionada. |
| `GET /authorities?type=agent&q=...` | Busca autoridades de autoria e outras contribuições. |
| `GET /authorities?type=subject&q=...` | Busca autoridades de assunto. |
| `POST /bibliographic/workspaces` | Persiste o primeiro salvamento. Retorna `201 Created`, ID, revisão, data, `Location` e `ETag`. |
| `GET /bibliographic/workspaces` | Lista, com paginação, os workspaces acessíveis ao usuário. |
| `GET /bibliographic/workspaces/{workspaceId}` | Retorna conteúdo, revisão atual, perfis e `ETag`. |
| `PUT /bibliographic/workspaces/{workspaceId}` | Substitui o conteúdo editável completo e grava nova revisão. |
| `POST /bibliographic/workspaces/{workspaceId}/validation` | Valida a revisão salva e devolve erros e avisos associados aos campos. |
| `POST /bibliographic/workspaces/{workspaceId}/publication` | Revalida a revisão, publica e retorna os IDs bibliográficos. |
| `GET /bibliographic/workspaces/{workspaceId}/publication` | Informa o resultado e o estado da indexação. |

## Modelo PostgreSQL

Use colunas e chaves estrangeiras para identidade, vínculos e campos de consulta. Use JSONB para descrições complementares variáveis por perfil e para o conteúdo das revisões.

| Tabela | Campos e regras principais |
| --- | --- |
| `works` | `id`, `preferred_title`, `metadata`. |
| `instances` | `id`, `work_id`, título transcrito, edição, editora, data transcrita, ano numérico quando determinável, URI do suporte e metadados. Preserve datas como `[1998?]`. |
| `instance_identifiers` | `id`, `instance_id`, esquema, valor original, valor normalizado e qualificador. O ISBN pertence à instância, que pode ter vários identificadores. |
| `items` | `id`, `instance_id`, código de barras, número de chamada e localização. |
| `authorities` | `id`, tipo, rótulo preferido e URI quando disponível. |
| `work_contributions` | Obra, autoridade, URI do papel e posição. |
| `work_subjects` | Obra e autoridade de assunto. |
| `cataloging_profiles` e `cataloging_profile_versions` | ID estável, tipo de entidade e definições versionadas. Cada versão disponibilizada é imutável. |
| `workspaces` e `workspace_revisions` (modelos de workspace) | Responsável, estado `open` ou `published`, revisão atual e datas. Cada revisão guarda conteúdo, autoria e data, com chave única em `(workspace_id, revision_no)`. |
| `workspace_revision_profiles` | Vínculo da revisão com a versão exata do perfil usado para cada entidade descrita. |

## Regras que a implementação deve preservar

- Aceite descrições incompletas no workspace. Valide a estrutura do payload e preserve termos, autoridades e versões de perfil. Aplique as permissões também na leitura e na listagem.
- Grave a revisão e atualize a revisão atual na mesma transação. Como proposta de contrato, use `If-Match` no `PUT` e devolva `412` quando a revisão estiver desatualizada. Verifique a precondição dentro da transação.
- Ao publicar, verifique os requisitos do perfil e a coerência dos vínculos. Preserve os IDs dos registros reutilizados. Grave o resultado e o estado publicado na mesma transação dos registros. A repetição da publicação da mesma revisão deve devolver os mesmos IDs.
- Consulte o PostgreSQL para detalhes por ID, vínculos, permissões e ISBN exato. Indexe `(scheme, value_normalized)` e permita devolver mais de uma instância candidata. A busca textual por título e autoria consulta o Elasticsearch, que pode ser reconstruído a partir dos dados publicados.
- Na etapa de indexação, a abordagem proposta é guardar o evento na mesma transação da publicação e processá-lo de forma assíncrona. Use o ID bibliográfico como chave no índice e permita repetição em falhas sem duplicar documentos.

## Ordem de implementação e aceite

| Incremento | Resultado verificável |
| --- | --- |
| 1. Workspace persistente | Salvar descrição incompleta, reabrir pelo ID, recuperar a versão do perfil e o conteúdo, salvar nova revisão e impedir que uma atualização desatualizada sobrescreva a mais recente. |
| 2. Consultas bibliográficas | Recuperar obra, comparar uma instância impressa e outra digital e localizar a edição por ISBN com e sem separadores. |
| 3. Validação e publicação | Apontar campos e vínculos inválidos, publicar a revisão válida, conferir os IDs e repetir a requisição sem duplicar registros. |
| 4. Descoberta | Encontrar o registro por título e autoria após indexar. Confirmar que uma falha permite reprocessamento e que o estado da indexação pode ser consultado. |

Ao chegar ao incremento correspondente, confirme as regras de compartilhamento de workspaces, os campos exigidos por perfil, o escopo de unicidade do código de barras e a política de deduplicação bibliográfica.

## Primeira solicitação para o Codex

> Leia este guia e inspecione a API atual. Implemente o incremento 1 de ponta a ponta no backend. Reaproveite o perfil existente, persista a versão exata em cada revisão e implemente criação, listagem, leitura e atualização dos workspaces no PostgreSQL. Inclua a migração, atualize o OpenAPI e execute as verificações de aceite. Informe os comandos executados e os resultados.

## Referências

- [Objetivo](https://docs.google.com/document/d/16jRC6MoPusq4NRFWfJJiaZ8ka349wgSZ/edit)
- [Planejamento](https://docs.google.com/document/d/1uJ1DRUV3_mhR9L7EuOdMuUgR_BBV_DlNVtZ5DMb1oBA/edit)
- [Endpoints](https://docs.google.com/spreadsheets/d/1Q8MwoLxuPl_l3ASXW-l2SqrGylZPfZhDBDQ1yHoO5FA/edit)
- [Models](https://docs.google.com/spreadsheets/d/1XMvennFdZRoLh3mBt5icB89Dpxb4Bm3ktr9hU5v3NHE/edit)
- [Drafts](https://docs.google.com/document/d/1c6E9dxqmnITjUsg3x-ksp04FV8zdb3FrswzcTkVQT-I/edit)
