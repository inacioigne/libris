# Libris API

API do Libris, desenvolvida com FastAPI e Python 3.14 ou superior.

Para instalar as dependências e iniciar o servidor de desenvolvimento, a partir
da pasta `api`:

```sh
uv sync
uv run fastapi dev
```

O endpoint `GET /health` responde com `{"status": "ok"}`. A documentação
interativa da API fica disponível em `/docs`.

## Criar um workspace bibliográfico

`POST /bibliographic/workspaces` aceita um objeto JSON com os dados ainda
incompletos do workspace (inclusive `{}`). Retorna `201 Created`, um corpo
`{"id": "<UUID>"}`, o cabeçalho `Location` com a URI do workspace e o
cabeçalho `ETag` com a versão inicial `"1"`.

O conteúdo é persistido no PostgreSQL como primeira revisão. A URI em `Location` permite consultar o recurso com `GET`. A resposta inclui
`id`, `revision`, `content`, `profiles` e `ETag`. `PUT` substitui o conteúdo
e cria uma revisão; envie o `ETag` atual em `If-Match`. A ausência do
cabeçalho retorna 428, revisão desatualizada retorna 412 e workspace publicado
retorna 409. O formato dos dados do
workspace poderá mudar quando o contrato de catalogação for definido.

## Executar com Docker Compose

Na raiz do repositório, construa a imagem e inicie a API em segundo plano:

```sh
docker compose up -d --build
```

A API fica disponível em `http://localhost:8000`. Para usar outra porta no
host, execute, por exemplo, `API_PORT=8080 docker compose up -d --build`.
O estado do serviço pode ser consultado com `docker compose ps`, e os logs com
`docker compose logs -f api`. Para interromper e remover o serviço, execute
`docker compose down`.

O Compose inicia o PostgreSQL e cria as tabelas existentes antes de iniciar a
API. Os dados permanecem no volume `postgres_data` após `docker compose down`.
As credenciais locais padrão estão em `.env.example`: copie-o para `.env` na
raiz para personalizá-las antes da primeira inicialização. Alterar credenciais
depois da criação do volume não altera automaticamente o usuário no banco.
Os valores padrão são exclusivos para desenvolvimento local.

Para iniciar a API fora do Compose, disponibilize um PostgreSQL e configure
`POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` e
`POSTGRES_PASSWORD` no ambiente, conforme necessário. Execute
`uv run python -m api.init_db` na pasta `api` antes de iniciar o servidor.

## Modelos de persistência

Os modelos SQLAlchemy em `src/api/cataloging/workspaces/models.py` e
`src/api/cataloging/profiles/models.py` descrevem as tabelas PostgreSQL
para perfis versionados, workspaces, revisões e seus vínculos. `owner_id` e
`author_id` são identificadores opacos enquanto a autenticação não estiver
implementada; `entity_key` identifica uma entidade no conteúdo da revisão.
A revisão atual e sua revisão correspondente devem ser gravadas na mesma
transação. A proteção de imutabilidade das versões atua nas alterações feitas
pelo ORM; SQL direto e operações em lote exigem proteção adicional no banco.

O comando de inicialização cria tabelas ausentes, mas não modifica tabelas já
existentes; alterações futuras de esquema exigem migrações. Até existir
autenticação, o responsável e o autor são registrados como `anonymous`.
Migrações, autenticação e filtragem de listagem por permissão permanecem para
uma etapa posterior.

Os nomes físicos legados `drafts`, `draft_revisions`, `draft_revision_profiles`
e `draft_id` permanecem no PostgreSQL para preservar bancos existentes. A API
usa `/bibliographic/workspaces`; a antiga URL `/bibliographic/drafts` não está
disponível. A renomeação física exige uma futura migração de esquema.
