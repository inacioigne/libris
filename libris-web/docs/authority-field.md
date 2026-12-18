# Vinculação de agentes no formulário dinâmico

O [resolver](../lib/templates/resolve.ts) combina o bind relativo do template com o caminho do grupo e obtém o lookup no profile. Exemplo de propriedade:

```json
"agent": { "value_type": "reference", "lookup": { "kind": "authority", "id": "agent" }, "max_occurs": 1, "min_occurs_on_publish": 1 }
```

No template: `{"bind":"agent","component":"authority-autocomplete","label":"Pessoa ou instituição"}`.
O [registry](../components/admin/cataloging/registry.ts) encaminha os metadados ao campo, inclusive dentro das linhas identificadas por row.id. Um lookup desconhecido não habilita edição livre.

O controlador RHF contém apenas o valor catalográfico; consulta, opções e destaque são locais ao combobox. Após 300 ms sem mudança, consultas de 2 a 300 caracteres passam por uma Server Action que valida os argumentos e usa searchAgents (ativos, primeiros 15, na ordem da API). O cleanup e a geração da pesquisa descartam respostas obsoletas. As ações não transportam a sessão nem detalhes internos de erro.

O provider por formulário percorre o documento antes da transformação para RHF, usando os caminhos e lookups resolvidos. Campos montados também podem pedir resolução após reset ou troca externa. A fila compartilhada deduplica e chama resolveAgents em lotes sequenciais de até 100. Estados de falha podem ser repetidos sem invalidar resultados bem-sucedidos. Resolver não escreve no formulário.

Setas destacam opções, Enter seleciona, Escape fecha ou cancela substituição e Tab navega normalmente. Somente leitura mantém a resolução, sem controles de edição. Uma referência ausente mostra o UUID; uma inativa mostra o nome e aviso; um texto legado é preservado e não é pesquisado automaticamente. Substituição não altera o documento até uma seleção; remoção grava string vazia e preserva campos irmãos.

Exemplo de contribuição serializada:

```json
{"contributions":[{"agent":"550e8400-e29b-41d4-a716-000000000000","roles":["http://id.loc.gov/vocabulary/relators/aut"]}]}
```

A ação **+ Cadastrar novo agente** abre o [cadastro rápido](./agent-quick-create.md) sem
 alterar o valor atual. O Drawer passa o agente criado (ou uma correspondência ativa)
ao mesmo callback usado pelo autocomplete: a referência compacta é registrada no provider
e apenas o UUID é gravado no controlador do campo de origem.
