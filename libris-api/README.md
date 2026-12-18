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

## Autenticação e acesso aos workspaces

Todas as operações em `/bibliographic/workspaces` exigem
`Authorization: Bearer $TOKEN`. Token ausente, inválido ou expirado retorna
`401` com `WWW-Authenticate: Bearer`; indisponibilidade do serviço de
autenticação retorna `503`.

Apenas o proprietário pode consultar, editar, excluir, validar ou publicar
um workspace. A listagem e seu total incluem somente workspaces da identidade
autenticada. Um workspace inexistente ou de outro usuário retorna a mesma
resposta `404`, com `{"detail":"Workspace não encontrado"}`, sem ETag nem
informações do recurso. A API usa o UUID interno do usuário autenticado para propriedade e autoria, não dados enviados pelo cliente.

## Criar um workspace bibliográfico

`POST /bibliographic/workspaces` exige conteúdo e um perfil de obra existente,
com versão explícita e `entity_key` igual a `$`. O conteúdo pode ser incompleto
ou vazio. Por exemplo:

```json
{"content": {}, "profiles": [{"entity_key": "$", "profile_id": "bibframe-work-default", "profile_version": "1.0.0"}]}
```

Importe a versão do perfil antes de criar o workspace. A API responde `422` se
o vínculo estiver ausente, for inválido ou a versão não existir. Retorna `201 Created`, um corpo
`{"id": "<UUID>"}`, o cabeçalho `Location` com a URI do workspace e o
cabeçalho `ETag` com a versão inicial `"1"`.

O conteúdo é persistido no PostgreSQL como primeira revisão. Consulte o recurso
na URI retornada em `Location`:

```sh
curl -i "http://localhost:8000/bibliographic/workspaces/$WORKSPACE_ID" \
  -H "Authorization: Bearer $TOKEN"
```

O corpo inclui `id`, `revision`, `content` e `profiles`, além do estado,
timestamps e resumos administrativos; o cabeçalho `ETag` identifica a revisão
corrente. As respostas GET enriquecidas usam `Cache-Control: private, no-store`.
Para substituir o conteúdo via `PUT`, envie o
ETag atual em `If-Match` (incluindo as aspas). Um PUT bem-sucedido retorna `204`
e um novo ETag.

`If-Match` controla concorrência, não substitui autorização. Em um PUT
autenticado, a ausência do cabeçalho retorna `428` antes da busca pelo recurso.
Com o cabeçalho presente, a API verifica a propriedade antes de comparar a
revisão; um ETag desatualizado de workspace próprio retorna `412`. Com a
revisão atual, editar um workspace próprio publicado retorna `409`. O
proprietário ainda pode consultá-lo, validá-lo e repetir a publicação.

## Excluir um workspace bibliográfico

`DELETE /bibliographic/workspaces/{workspace_id}` exige autenticação e exclui
um workspace aberto do próprio usuário, incluindo suas revisões e vínculos de
perfil. Retorna `204` sem corpo; um workspace inexistente ou de outro usuário
retorna `404`, e um workspace publicado retorna `409`.

## Publicar um workspace bibliográfico

Com um token de acesso, envie `POST /bibliographic/workspaces/{workspace_id}/publication`
sem corpo. A operação bloqueia o workspace, revalida a revisão corrente com o
perfil versionado vinculado e publica a obra e o estado na mesma transação.

```sh
curl -i -X POST "http://localhost:8000/bibliographic/workspaces/$WORKSPACE_ID/publication" \
  -H "Authorization: Bearer $TOKEN"
```

A primeira publicação retorna `201 Created`; chamadas repetidas retornam `200 OK`
e os mesmos IDs persistidos:

```json
{"workspace_id":"00000000-0000-0000-0000-000000000001","revision":2,"state":"published","records":[{"entity_key":"$","entity_type":"work","id":"00000000-0000-0000-0000-000000000002","published_by":{"id":"00000000-0000-0000-0000-000000000003","display_name":"Caio Lima","picture_url":null},"published_at":"2026-12-13T12:00:00+00:00"}]}
```

Workspace inexistente ou de outro usuário retorna 404. Conteúdo inválido retorna
422 com `detail` contendo a resposta de validação, inclusive `errors` e `warnings`;
perfil indisponível, inválido ou incompatível retorna 503. Vínculos ainda não
suportados ou resultado histórico indisponível retornam 409. A edição de um
workspace publicado retorna 409. O conteúdo completo da revisão é preservado
em JSONB vinculado à obra; o título principal também é gravado em `works`.
O mapeamento de publicação suporta `bibframe-work-default` nas versões
`1.0.0` (histórica) e `2.0.0`. A versão efetivamente vinculada à revisão é
usada sem atualização automática. Na versão `2.0.0`, contribuições são
persistidas em `work_contributions`, com URIs de papéis LOC preservadas;
referências inválidas impedem a publicação. Outros perfis ou versões retornam
409. Nenhuma instância ou exemplar é criado nesta operação.

## Resumos de usuários e contratos de workspace

`UserSummary` é o contrato reutilizável de atribuição (`id` UUID interno,
`display_name` e `picture_url`, que pode ser `null`). Ele não expõe e-mail,
username, estado da conta, identidades OIDC ou permissões. `UserMe` é diferente:
é o perfil completo do usuário autenticado em `GET /users/me`, com username,
e-mail, status e timestamps próprios. Os dois schemas têm finalidades distintas.

Nos workspaces, `created_by` identifica quem o criou originalmente; `owner` é
o responsável atual e determina sozinho a autorização; `last_modified_by` é o
autor da revisão apontada por `current_revision` (não é necessariamente quem
consultou, publicou ou atualizou `updated_at`). `published_by` identifica o
publicador efetivo da publicação e `published_at` é o instante persistido pelo
PostgreSQL. Os dois últimos campos podem ser `null` em dados históricos, sem
tentativa de reconstrução. Usuários posteriormente inativos ou bloqueados
continuam identificados nas atribuições históricas, sem expor o status.

`GET /bibliographic/workspaces` devolve resumos paginados, sem o JSONB
completo, identidades nem e-mails. O campo `title` contém o título principal
da revisão corrente (`title.main_title`) ou `null` quando ausente, vazio ou
incompatível; a leitura aceita ocorrência única em lista como a publicação.
O campo `authors` contém as referências de autoridade em `contributions[].agent`
na ordem do conteúdo, sem duplicatas; conteúdo incompleto ou malformado resulta
em lista vazia ou omite apenas as entradas inválidas.
Exemplo de item (criador distinto do responsável):

```json
{"items":[{"id":"00000000-0000-0000-0000-000000000010","state":"open","revision":2,"title":"Dom Casmurro","authors":["00000000-0000-0000-0000-000000000030"],"created_at":"2026-12-12T12:00:00+00:00","updated_at":"2026-12-13T12:00:00+00:00","created_by":{"id":"00000000-0000-0000-0000-000000000001","display_name":"Ana Silva","picture_url":null},"owner":{"id":"00000000-0000-0000-0000-000000000002","display_name":"Bruno Costa","picture_url":"https://example.org/bruno.jpg"},"last_modified_by":{"id":"00000000-0000-0000-0000-000000000003","display_name":"Caio Lima","picture_url":null}}],"total":1,"limit":20,"offset":0}
```

`GET /bibliographic/workspaces/{workspace_id}` mantém `content` BIBFRAME e
`profiles` intactos, acrescenta os mesmos campos administrativos e uma lista
`publication_records` (vazia em workspaces abertos e ordenada por `entity_key`
quando publicada). `Cache-Control: private, no-store` protege as respostas
enriquecidas. O ETag continua representando `current_revision` para `If-Match`;
mudanças posteriores no nome ou imagem podem mudar a representação sem criar
uma revisão. Uma futura etapa deve avaliar separar o token de concorrência de
um validador HTTP da representação completa; não há respostas 304 para estas
representações.

Exemplo completo de workspace publicado (inclui publicador sem imagem):

```json
{"id":"00000000-0000-0000-0000-000000000010","state":"published","revision":2,"created_at":"2026-12-12T12:00:00+00:00","updated_at":"2026-12-13T12:00:00+00:00","created_by":{"id":"00000000-0000-0000-0000-000000000001","display_name":"Ana Silva","picture_url":null},"owner":{"id":"00000000-0000-0000-0000-000000000002","display_name":"Bruno Costa","picture_url":"https://example.org/bruno.jpg"},"last_modified_by":{"id":"00000000-0000-0000-0000-000000000003","display_name":"Caio Lima","picture_url":null},"content":{"title":{"main_title":"Dom Casmurro"}},"profiles":[{"entity_key":"$","profile_id":"bibframe-work-default","profile_version":"1.0.0"}],"publication_records":[{"entity_key":"$","entity_type":"work","id":"00000000-0000-0000-0000-000000000020","published_by":{"id":"00000000-0000-0000-0000-000000000003","display_name":"Caio Lima","picture_url":null},"published_at":"2026-12-13T12:00:00+00:00"}]}
```

A recuperação usa projeções SQLAlchemy explícitas e JOINs para criador,
proprietário e autor da revisão corrente; publicações e publicadores são
carregados em uma consulta em lote com LEFT OUTER JOIN. Assim, quantidade de
consultas não cresce com o número de workspaces ou publicações (sem N+1).
Não são feitas chamadas ao Keycloak para resolver dados cadastrais.

Exemplo de leitura usando `httpx`, adequado a uma célula de notebook:

```python
import os
import httpx

base_url = os.getenv("LIBRIS_API_URL", "http://localhost:8000")
token = os.getenv("LIBRIS_TOKEN", "token-ficticio")
headers = {"Authorization": f"Bearer {token}"}

with httpx.Client(base_url=base_url, headers=headers) as client:
    listing = client.get("/bibliographic/workspaces", params={"limit": 20, "offset": 0})
    listing.raise_for_status()
    item = listing.json()["items"][0]
    detail = client.get(f"/bibliographic/workspaces/{item['id']}")
    detail.raise_for_status()
    workspace = detail.json()

print(item["created_by"]["display_name"])
print(item["owner"]["display_name"], item["owner"]["picture_url"])
print(workspace["last_modified_by"]["display_name"])
for record in workspace["publication_records"]:
    print(record["published_by"]["display_name"] if record["published_by"] else None,
          record["published_at"])
```

O resultado de `POST /bibliographic/workspaces/{workspace_id}/publication`
usa o mesmo formato `PublicationRecord` e mantém os dados efetivamente
persistidos tanto na primeira publicação (`201`) quanto na repetição (`200`).
Ambos retornam `Cache-Control: private, no-store`.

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
`author_id` são UUIDs internos; `entity_key` identifica uma entidade no conteúdo da revisão.
A revisão atual e sua revisão correspondente devem ser gravadas na mesma
transação. A proteção de imutabilidade das versões atua nas alterações feitas
pelo ORM; SQL direto e operações em lote exigem proteção adicional no banco.

O Alembic cria o esquema inicial ou renomeia as tabelas legadas existentes,
preservando seus dados. A listagem filtra pelo UUID do proprietário.

As tabelas usam os nomes `workspaces`, `workspace_revisions` e
`workspace_revision_profiles`; as revisões e seus vínculos usam a coluna física `workspace_id`. A antiga
URL `/bibliographic/drafts` não está disponível.

## Usuários e identidades externas

A tabela `users` armazena a identidade interna do Libris, com UUID próprio e
dados de perfil. Cada usuário pode existir sem identidade externa ou ter várias.
A tabela `user_identities` vincula a um usuário o par OIDC `issuer` e `subject`
exatamente como fornecido. O par é único; o e-mail não é usado para associar
contas. O banco impede excluir um usuário enquanto houver identidades vinculadas.

O Keycloak continua responsável por autenticação, credenciais e emissão de
tokens. A API valida o **access token** antes de extrair a identidade; o
provisionamento não consulta o Keycloak, não armazena tokens e não concede
permissões.

### Migração 0008 → 0009: propriedade e autoria

`Identity.id` é o hash legado do par exato emissor/sujeito; `User.id` é o UUID
permanente retornado por `GET /users/me`. Duas identidades vinculadas à mesma
conta ativa acessam os mesmos workspaces. Coincidências de nome, usuário ou
e-mail não concedem acesso. As FKs indexadas usam `ON DELETE RESTRICT`.

```mermaid
erDiagram
    USERS ||--o{ USER_IDENTITIES : autentica
    USERS ||--o{ WORKSPACES : possui
    USERS ||--o{ WORKSPACE_REVISIONS : escreve
    WORKSPACES ||--|{ WORKSPACE_REVISIONS : possui
```

Na revisão 0008, confirme o destino local e execute, na pasta da API:

```sh
uv run alembic current
uv run python migrations/versions/0009_workspace_user_references.py
```

O diagnóstico somente leitura conta hashes distintos na união de proprietários e
autores. Se houver pendências, mantenha a API anterior: cada titular deve acessar
`GET /users/me` com o token da identidade original. Repita o diagnóstico.
Valores anônimos, inválidos ou ambíguos exigem investigação com evidência da
origem; não atribua usuários por aproximação nem ignore a falha com stamp.

Suspenda as escritas, faça backup com `pg_dump -Fc` fora do Git e confira-o
com `pg_restore --list`. Execute `uv run alembic upgrade head`, confira
`current`, as contagens e `uv run alembic check` antes de iniciar a nova API.
A migration recalcula SHA-256 sobre o JSON compacto UTF-8 sem normalização,
valida novamente sob bloqueio transacional e preenche os UUIDs em lote.
As colunas opcionais `legacy_owner_id` e `legacy_author_id` preservam os hashes
originais, não integram o contrato HTTP e não autorizam operações.

Teste o downgrade somente em banco descartável: registros históricos exigem
que o hash ainda corresponda à conta; novos registros exigem exatamente uma
identidade externa compatível. Uma associação impossível interrompe toda a
transação. A remoção das colunas históricas exige outra migration.

### Atribuições da catalogação (revisão 0010)

| Campo | Significado e atribuição |
|---|---|
| `workspaces.created_by_id` | Criador original. O serviço grava o UUID autenticado na criação e nenhuma operação posterior o altera. |
| `workspaces.owner_id` | Responsável atual. Inicia igual ao criador; é o único destes campos que determina acesso. |
| `workspace_revisions.author_id` | Operador que salvou aquela revisão; revisões posteriores não substituem sua autoria. |
| `workspace_publication_records.published_by_id` | Operador autenticado que efetivamente publicou. |
| `workspace_publication_records.published_at` | Instante da primeira publicação bem-sucedida, com fuso, obtido do PostgreSQL uma vez por operação. |

Esses campos identificam operadores do Libris, não autores bibliográficos
representados em BIBFRAME. Não fazem parte dos payloads administrativos do
cliente nem alteram as respostas. A primeira publicação cria obra, registro
e metadados na mesma transação (201); uma repetição autorizada apenas lê o
resultado persistido (200), inclusive se os metadados históricos forem nulos.

```mermaid
erDiagram
    USERS ||--o{ WORKSPACES : cria
    USERS ||--o{ WORKSPACES : responde_por
    WORKSPACES ||--|{ WORKSPACE_REVISIONS : possui
    USERS ||--o{ WORKSPACE_REVISIONS : escreve
    WORKSPACE_REVISIONS ||--o{ WORKSPACE_PUBLICATION_RECORDS : origina
    USERS o|--o{ WORKSPACE_PUBLICATION_RECORDS : publica
```

Para migrar de 0009, suspenda as escritas e faça backup. Execute
`uv run alembic current`, `uv run alembic upgrade head` e `uv run alembic check`
na pasta da API. A migration recupera o criador exclusivamente pelo autor da
revisão 1. Se ela faltar ou não tiver usuário válido, a transação é interrompida:
investigue o histórico, sem usar o proprietário atual como substituto.
A versão anterior não registrava publicador e instante de publicação; os dois
campos permanecem nulos no legado. As novas FKs impedem exclusão do usuário
referenciado e uma constraint rejeita pares de publicação parcialmente nulos.

Execute a suíte conforme **Testar a API e a autorização dos workspaces**, com
PostgreSQL dedicado e `LIBRIS_TEST_DATABASE=1`. O downgrade para 0009 descarta
os três novos campos, inclusive atribuições registradas após o upgrade; valide-o
apenas no banco descartável. Ele não remove revisões, obras ou publicações.

### Provisionamento Just-in-Time (JIT)

O serviço `resolve_or_provision_user` recebe uma identidade já autenticada.
No primeiro uso, cria o usuário interno e o vínculo externo na mesma
transação. Nos usos seguintes, resolve o mesmo UUID pelo par exato
`(issuer, subject)`, sem associar usuários por e-mail ou username. O serviço
é aplicado por `get_current_user` a GET `/users/me` e a todo o router de workspaces bibliográficos.
Contas inativas ou bloqueadas recebem o mesmo 403, sem sincronização. Rotas
públicas não provisionam usuários.

| Claim do access token | Destino | Obrigatório |
| --- | --- | --- |
| `iss` | `Identity.issuer` | Sim |
| `sub` | `Identity.subject` | Sim |
| `preferred_username` | `Identity.username` | Não |
| `name` | `Identity.display_name` | Não |
| `given_name`, `family_name` | Nome composto se `name` não for válido | Não |
| `email` | `Identity.email` | Não |
| `picture` | `Identity.picture_url` | Não |

A autenticação também exige `exp`, `aud` e `typ=Bearer`. Na criação, o nome
segue a ordem: nome completo, composição de nome e sobrenome disponíveis,
username, então “Usuário Libris”. Nunca usa e-mail, hash ou subject como nome.
Nomes e usernames são limitados a 255 caracteres; e-mails inválidos ou com
mais de 320 caracteres são descartados. A imagem deve ser uma URL HTTP(S)
absoluta com host e não é baixada.

Para usuários ativos, apenas valores válidos e diferentes são sincronizados.
Username e nome genérico servem de fallback na criação, não substituem o nome
de exibição existente. Com múltiplos vínculos, o serviço só completa atributos
compartilhados ausentes; o username pode mudar apenas no vínculo autenticado.
O serviço não altera status nem datas de criação ou de login. Usuários
`inactive` e `blocked` são retornados sem sincronização. `last_synced_at` é
o instante da última sincronização que efetivamente persistiu dados, incluindo
a criação inicial; resoluções sem mudanças não emitem UPDATE.

A consulta recupera o vínculo e o usuário juntos. Bloqueios de linha serializam
sincronizações do mesmo usuário. Na criação, um SAVEPOINT contém as duas
inserções. Se o PostgreSQL indicar violação de
`uq_user_identities_issuer_subject`, apenas o SAVEPOINT é revertido. Sob
`READ COMMITTED`, a nova consulta recupera o usuário vencedor sem deixar
órfãos. Outros erros de integridade são propagados. Se o vencedor não estiver
visível, o serviço lança `ProvisioningConflictError`; o chamador pode
repetir em uma nova transação.

O chamador controla a transação externa. O serviço faz flush, não commit;
rollback do chamador desfaz todo o provisionamento. Exemplo, recebendo uma
identidade já validada pela API:

```python
from uuid import UUID

from api.auth import Identity
from api.database import SessionLocal
from api.users.service import resolve_or_provision_user


def resolve_user_id(authenticated: Identity) -> UUID:
    with SessionLocal.begin() as session:
        return resolve_or_provision_user(session, authenticated).id
```

`get_session` fecha a sessão sem commit automático. Antes do handler,
`get_current_user` confirma a transação de provisionamento, inclusive em GET.
Uma falha nessa transação impede a operação bibliográfica. A operação tem sua
própria transação: mesmo um primeiro acesso que retorna 404 mantém a conta criada.

Para criar as tabelas no PostgreSQL de desenvolvimento, execute na pasta
`api`, com as variáveis `POSTGRES_*` do banco local:

```sh
uv run alembic upgrade head
```

## Autenticação local com Keycloak

Na raiz, copie `.env.example` para `.env`, defina credenciais locais e execute
`docker compose up -d --build`. Acesse http://localhost:8080/admin/ com as
credenciais administrativas, selecione o realm `libris`, crie um usuário em
Users e defina uma senha em Credentials (desative Temporary). O realm é importado
somente quando ainda não existe; mudanças no JSON não atualizam um realm já
persistido. Os dados do Keycloak permanecem no volume `keycloak_data`.

O cliente confidencial `libris-web` usa Authorization Code com PKCE S256 e
aceita o callback local `http://localhost:3000/api/auth/callback/keycloak` e o
retorno pós-logout `http://localhost:3000/`. Em um realm já existente, cadastre
a raiz de `APP_ORIGIN` em **Valid post logout redirect URIs** no cliente web.
O mapper inclui `libris-api` como audiência no token de acesso, não no ID token.
Para os claims cadastrais do JIT, verifique no realm efetivo os mappers dos
client scopes padrão `profile` (username e nomes) e `email`. O frontend
solicita `openid profile`; se `email` estiver configurado como escopo opcional,
o access token pode não recebê-lo. O JSON versionado não configura um mapper
específico para `picture` nem fornece esse atributo: para sincronizar imagens,
verifique se o mapper do escopo `profile` já o emite no **access token** e
configure o atributo de origem ou acrescente um mapper se necessário.
Esses claims são opcionais e nenhum ajuste no realm é necessário para criar
o vínculo básico.

Em um realm já existente, configure o cliente pela administração do Keycloak
usando `../keycloak/libris-realm.json` como referência, sem recriar o realm.
Para que o frontend receba as roles do realm, adicione ao cliente `libris-web`
o mapper `libris-web-realm-roles` do mesmo JSON: tipo **User Realm Role**,
claim `roles`, multivalorada e incluída no ID token. Faça login novamente
depois de configurar o mapper; as sessões anteriores não contêm as roles.
Guarde o segredo gerado pelo Keycloak em `OIDC_CLIENT_SECRET` no ambiente
privado do servidor Next.js (localmente, em `libris-web/.env.local`). Não use
o prefixo `NEXT_PUBLIC_`. Configure também `WEB_SESSION_DATABASE_URL`,
`WEB_SESSION_KEYS`, `WEB_SESSION_ACTIVE_KEY` e `WEB_SESSION_SECONDS` para a
persistência PostgreSQL das sessões. A configuração, migração, rotação das
chaves e limpeza estão descritas em
[`docs/arquitetura/sessoes-administrativas.md`](../docs/arquitetura/sessoes-administrativas.md).

Com o Next.js em `http://localhost:3000`, inicie o login em `/api/auth/login`.
O callback valida o retorno do Keycloak, grava a sessão criptografada no
PostgreSQL e emite um cookie `HttpOnly` com somente um identificador opaco. A
área `/admin` valida a sessão no banco; os tokens permanecem cifrados no
servidor e são enviados à API FastAPI somente pelo BFF.

Execute `python3 scripts/token-local.py` na raiz, abra a URL exibida e faça login.
O script usa Authorization Code com PKCE e recebe o retorno em
`http://localhost:8765/callback`. Copie o token de acesso exibido e chame:

```sh
TOKEN='cole-o-token-de-acesso'
curl -i http://localhost:8000/bibliographic/workspaces \
  -H "Authorization: Bearer $TOKEN" -H 'Content-Type: application/json' \
  -d '{"content":{"title":{}},"profiles":[{"entity_key":"$","profile_id":"bibframe-work-default","profile_version":"1.0.0"}]}'
curl -i http://localhost:8000/bibliographic/workspaces \
  -H 'Content-Type: application/json' -d '{}'
```

A primeira chamada retorna 201, `Location` e `ETag`; a segunda retorna 401.
Para listar os próprios workspaces e retomar um deles pelo ID:

```sh
curl -i 'http://localhost:8000/bibliographic/workspaces?limit=20&offset=0' \
  -H "Authorization: Bearer $TOKEN"
```

A resposta contém `items`, `total`, `limit` e `offset`; os itens trazem estado,
revisão atual e datas, ordenados pela atualização mais recente. O conteúdo
completo pode ser consultado pelo ID retornado.
O emissor exato é `http://localhost:8080/realms/libris`; dentro do Compose a
API consulta as chaves em `http://keycloak:8080/realms/libris/protocol/openid-connect/certs`.
Fora do Compose, configure `OIDC_ISSUER`, `OIDC_JWKS_URL` e `OIDC_AUDIENCE`
conforme necessário. Os serviços de catalogação recebem somente o UUID interno resolvido pela API.

## Listar perfis de catalogação

`GET /cataloging-profiles` lista os perfis com versão recomendada, ordenados por
 tipo de entidade e ID. O parâmetro opcional `entity_type` aceita `work`,
`instance` ou `item`. O rótulo vem da definição da versão recomendada; versões
mais recentes só passam a ser recomendadas quando importadas.

Para importar o perfil inicial depois de aplicar as migrações, na pasta `api`:

```sh
uv run python -m api.cataloging.profiles.import_profile cataloging_profiles/bibframe-work-default/1.0.0.json
```

A carga é transacional e idempotente quanto à definição; uma definição diferente
para a mesma versão é rejeitada. Cada importação bem-sucedida passa a recomendar
a versão importada, inclusive ao reimportar uma versão já existente. A definição
completa é consultada no PostgreSQL em
`GET /cataloging-profiles/bibframe-work-default/versions/1.0.0`.

## Testar a API e a autorização dos workspaces

Use exclusivamente um PostgreSQL dedicado a testes. Antes de executar a
suíte, confirme que `POSTGRES_HOST`, `POSTGRES_PORT`, `POSTGRES_DB`,
`POSTGRES_USER` e `POSTGRES_PASSWORD` apontam para esse banco, nunca para o
banco de desenvolvimento ou do Keycloak. Na pasta `api`, execute:

```sh
export LIBRIS_TEST_DATABASE=1
uv run alembic upgrade head
uv run python -m unittest discover -s tests -v
```

Para executar somente os testes de autorização, mantenha as mesmas variáveis
e use `uv run python -m unittest discover -s tests -p test_workspace_authorization.py -v`.
Para testar somente o provisionamento use
`uv run python -m unittest discover -s tests -p test_user_provisioning.py -v`
com as mesmas variáveis. Os testes usam sessões independentes para disputar
a mesma identidade no PostgreSQL e verificam o commit em uma nova sessão.
Os testes não precisam de um Keycloak ativo. Sem `LIBRIS_TEST_DATABASE=1`, os
cenários de integração com PostgreSQL são ignorados.

## Buscar obras no catálogo

`GET /works` aceita um filtro opcional: `q`, trecho de título ou nome
de agente, ou `isbn`, ISBN-10/13 com dígito verificador válido. Sem filtro,
lista as obras mais recentemente cadastradas. Por exemplo:

```sh
curl 'http://localhost:8000/works?limit=20&offset=0'
curl 'http://localhost:8000/works?q=Machado&limit=20&offset=0'
curl 'http://localhost:8000/works?isbn=978-85-359-1484-9'
```

A resposta contém `items`, `total`, `limit` e `offset`. Sem filtro, a ordem é
por data de cadastro decrescente e ID decrescente; nas buscas, por título e ID.
Obras anteriores à migração recebem a mesma data, pois a data original não era registrada. A busca por ISBN inclui somente as instâncias correspondentes. Filtros
inválidos retornam 422; ausência de resultados retorna 200 com `items` vazio.
A busca lê as tabelas de catálogo e não inclui revisões de workspaces. A publicação de workspaces cria obras nessas tabelas.

## Reaproveitar obra ou edição

A partir do `id` retornado por `GET /works`, consulte `GET /works/{work_id}`
e `GET /works/{work_id}/instances?limit=20&offset=0`. A lista é ordenada pelo
ID da instância e usa `items`, `total`, `limit` e `offset`. Cada item contém
`work_id`, metadados da edição e `isbn` como lista (vazia quando não há ISBN);
metadados opcionais ausentes são `null`. Consulte a edição escolhida por
`GET /instances/{instance_id}` e use seu `id` no fluxo posterior de exemplar.
Obra ou instância inexistente retorna 404; UUID ou paginação inválidos retornam
422. Como na busca, essas rotas consultam o catálogo sem exigir autenticação e
não incluem rascunhos de workspaces.

## Importar vocabulários controlados

Após aplicar as migrações, execute na pasta `api`:

```sh
uv run python -m api.cataloging.vocabularies.import_vocabulary \
  cataloging_profiles/vocabularies/languages.madsrdf.ttl \
  --vocabulary-id loc-languages --version 1.0.0 --label "Idiomas" \
  --scheme-uri http://id.loc.gov/vocabulary/languages \
  --source-uri https://id.loc.gov/download/vocabulary/languages.madsrdf.ttl.gz
```

Acrescente `--dry-run` para validar o arquivo local e exibir seu SHA-256 e as
contagens sem conectar ao banco. A URI de origem é apenas metadado; a entrada é
sempre o arquivo local. `1.0.0` é uma versão local de exemplo, informada pelo
operador, e não uma versão declarada pela Library of Congress. Para importar
uma nova edição, informe outra versão e o novo arquivo: as edições anteriores
permanecem disponíveis. A mesma versão e checksum é idempotente; outro checksum
para a mesma versão é rejeitado.

O leitor seleciona autoridades associadas ao esquema e autoridades
 descontinuadas de suas coleções compartilhadas. Literais sem idioma usam `und`;
variantes sem preferido no mesmo idioma promovem a primeira variante ordenada a
preferida e geram aviso. Preferidos distintos para um mesmo idioma são rejeitados.
As URIs são preservadas literalmente.

## Consultar meu perfil

`GET /users/me` exige um access token Bearer. O primeiro acesso provisiona e
persiste a conta automaticamente. A resposta 200 contém o UUID interno do
Libris (`id`, não o subject do Keycloak), `display_name`, `status`,
`created_at`, `updated_at`, `username`, `email`, `picture_url` e
`last_login_at`. Esses quatro últimos campos podem ser nulos, mas não são
omitidos. Os timestamps incluem fuso horário; a consulta não registra login.
O username é o valor persistido para o emissor e subject do token atual,
mesmo quando o token não repete o claim. A resposta usa
`Cache-Control: private, no-store`.

Credencial ausente, inválida ou expirada retorna 401; conta local bloqueada ou
inativa retorna 403 (`Acesso negado`); autenticação indisponível retorna 503.

```sh
curl -X GET http://localhost:8000/users/me \
    -H "Authorization: Bearer ${TOKEN}" \
    -H "Accept: application/json"
```

Em um notebook, com `access_token` contendo o token obtido no login:

```python
import httpx

response = httpx.get(
    "http://localhost:8000/users/me",
    headers={"Authorization": f"Bearer {access_token}", "Accept": "application/json"},
    timeout=10.0,
)
response.raise_for_status()
current_user = response.json()
print(current_user)
```
