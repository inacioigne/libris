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
e cria uma revisão; envie o token de acesso e o `ETag` atual em `If-Match`. A ausência do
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

O Compose inicia o PostgreSQL e aplica as migrações Alembic antes de iniciar a
API. Os dados permanecem no volume `postgres_data` após `docker compose down`.
As credenciais locais padrão estão em `.env.example`: copie-o para `.env` na
raiz para personalizá-las antes da primeira inicialização. Alterar credenciais
depois da criação do volume não altera automaticamente o usuário no banco.
Os valores padrão são exclusivos para desenvolvimento local.

Para iniciar a API fora do Compose, disponibilize um PostgreSQL e configure
`POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`, `POSTGRES_USER` e
`POSTGRES_PASSWORD` no ambiente, conforme necessário. Execute
`uv run alembic upgrade head` na pasta `api` antes de iniciar o servidor.

## Modelos de persistência

Os modelos SQLAlchemy em `src/api/cataloging/workspaces/models.py` e
`src/api/cataloging/profiles/models.py` descrevem as tabelas PostgreSQL
para perfis versionados, workspaces, revisões e seus vínculos. `owner_id` e
`author_id` são identificadores opacos; `entity_key` identifica uma entidade no conteúdo da revisão.
A revisão atual e sua revisão correspondente devem ser gravadas na mesma
transação. A proteção de imutabilidade das versões atua nas alterações feitas
pelo ORM; SQL direto e operações em lote exigem proteção adicional no banco.

O Alembic cria o esquema inicial ou renomeia as tabelas legadas existentes,
preservando seus dados. Registros históricos mantêm `anonymous`. A filtragem
de listagem por permissão permanece para uma etapa posterior.

As tabelas usam os nomes `workspaces`, `workspace_revisions` e
`workspace_revision_profiles`; a coluna física `draft_id` permanece. A antiga
URL `/bibliographic/drafts` não está disponível.

## Autenticação local com Keycloak

Na raiz, copie `.env.example` para `.env`, defina credenciais locais e execute
`docker compose up -d --build`. Acesse http://localhost:8080/admin/ com as
credenciais administrativas, selecione o realm `libris`, crie um usuário em
Users e defina uma senha em Credentials (desative Temporary). O realm é importado
somente quando ainda não existe; mudanças no JSON não atualizam um realm já
persistido. Os dados do Keycloak permanecem no volume `keycloak_data`.

Execute `python3 scripts/token-local.py` na raiz, abra a URL exibida e faça login.
O script usa Authorization Code com PKCE e recebe o retorno em
`http://localhost:8765/callback`. Copie o token de acesso exibido e chame:

```sh
TOKEN='cole-o-token-de-acesso'
curl -i http://localhost:8000/bibliographic/workspaces \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"title":"Uma obra","language":null}'
curl -i http://localhost:8000/bibliographic/workspaces \
  -H 'Content-Type: application/json' -d '{}'
```

A primeira chamada retorna 201, `Location` e `ETag`; a segunda retorna 401.
O emissor exato é `http://localhost:8080/realms/libris`; dentro do Compose a
API consulta as chaves em `http://keycloak:8080/realms/libris/protocol/openid-connect/certs`.
Fora do Compose, configure `OIDC_ISSUER`, `OIDC_JWKS_URL` e `OIDC_AUDIENCE`
conforme necessário. A identidade gravada é um hash estável do par emissor e
sujeito. Registros históricos anônimos permanecem intactos; GET e PUT ainda não
verificam a propriedade do workspace e não devem ser expostos como serviços de produção.

## Listar perfis de catalogação

`GET /cataloging-profiles` lista os perfis com versão recomendada, ordenados por
 tipo de entidade e ID. O parâmetro opcional `entity_type` aceita `work`,
`instance` ou `item`. O rótulo vem da definição da versão recomendada; versões
mais recentes não substituem automaticamente a recomendação.

Para importar o perfil inicial depois de aplicar as migrações, na pasta `api`:

```sh
uv run python -m api.cataloging.profiles.import_profile cataloging_profiles/bibframe-work-default/1.0.0.json
```

A carga é transacional e idempotente; uma definição diferente para a mesma
versão é rejeitada. O primeiro perfil importado recebe uma recomendação;
importações posteriores preservam a recomendação existente. A definição completa
é consultada no PostgreSQL em
`GET /cataloging-profiles/bibframe-work-default/versions/1.0.0`.

Execute os testes de integração somente em um banco de teste dedicado, já
migrado, com as variáveis `POSTGRES_*` correspondentes e
`LIBRIS_TEST_DATABASE=1`:

```sh
uv run python -m unittest discover -s tests -v
```
