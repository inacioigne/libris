# Validação referencial de workspaces

A validação de `POST /bibliographic/workspaces/{workspace_id}/validation` usa a
definição exata do profile vinculada à revisão. Os campos de referência são
descobertos recursivamente por `value_type: reference` e `lookup`; templates e
nomes conhecidos de propriedades não participam da decisão. A publicação chama
o mesmo `validate_snapshot()` e, portanto, aplica a mesma política.

## Vocabulários e versões

`lookup.version`, quando declarado no profile, determina a versão consultada.
Para profiles importados sem versão explícita, a API usa `1.0.0`, que é a
versão explicitamente solicitada pelo consumidor atual do formulário
(`libris-web/components/admin/workspaces/languages.ts`). Não se escolhe a
versão mais recente nem se infere uma versão pela ordem do banco. Dessa forma,
um profile histórico continua reprodutível; uma configuração cuja versão não
foi importada retorna `vocabulary_version_unavailable` em vez de aprovar a URI.

O status `deprecated` produz aviso, mas não impede publicação. Conceitos são
resolvidos pelo trio vocabulário/versão/URI, e `scheme_uri` do profile, quando
presente, também é conferido.

## Códigos referenciais

Erros: `invalid_reference_id`, `authority_not_found`,
`authority_type_mismatch`, `authority_inactive`, `authority_class_mismatch`,
`vocabulary_not_found`, `vocabulary_version_unavailable`,
`vocabulary_scheme_mismatch` e `concept_not_found`.

Aviso: `deprecated_concept`. Os campos apontam para a ocorrência exata via
JSON Pointer (RFC 6901). A resposta HTTP não foi alterada. Erros deixam
`WorkspaceRevision.valid` falso; somente avisos permitem `valid: true`.

## Pendência de publicação

A publicação permanece restrita ao vínculo `bibframe-work-default/1.0.0`, como
previsto para esta etapa. O profile `2.0.0` traz lookups referenciais e deve ser
objeto de uma etapa posterior antes de ser aceito pela publicação.
