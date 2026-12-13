# Sessões administrativas do frontend

## Estado implementado

O Next.js atua como BFF OIDC. O Authorization Code + PKCE permanece em
`libris-web/app/api/auth/login/route.ts` e
`libris-web/app/api/auth/callback/keycloak/route.ts`. O callback cria uma sessão
opaca persistida em PostgreSQL; `libris-web/proxy.ts` valida essa sessão antes
de liberar `/admin/:path*`. Os componentes de servidor recuperam identidade e
token por `libris-web/app/api/auth/session.ts`. A API FastAPI continua validando
o bearer token e as permissões da operação (por exemplo,
`api/src/api/auth.py`); uma sessão do frontend não concede autorização irrestrita.

## Armazenamento e criptografia

A migração `libris-web/migrations/0001_oidc_sessions.up.sql` cria o schema
`libris_web` e a tabela `sessions`. `session_id_hash` é SHA-256 de um valor
aleatório de 256 bits entregue no cookie. Tokens e atributos de identidade são
serializados dentro de AES-256-GCM; banco guarda nonce, tag, ciphertext e o ID
da chave, nunca tokens em texto claro. Os dados do usuário ficam associados a
`user_sub`; expiração e revogação são colunas do registro.

`WEB_SESSION_KEYS` é um JSON de `{ "id": "base64-de-32-bytes" }` e
`WEB_SESSION_ACTIVE_KEY` indica a chave usada para novas gravações. Mantenha
chaves anteriores disponíveis enquanto existirem sessões cifradas com elas;
na leitura, os dados são regravados com a chave ativa. Após o período máximo de
sessão e a migração, retire as chaves antigas. Gere valores fora do Git, por
exemplo execute `node -e 'console.log(require("node:crypto").randomBytes(32).toString("base64"))'`
uma vez para cada ID de chave e monte o JSON em `.env.local`; nunca use as
chaves deste exemplo como segredo. O placeholder `{}` em `.env.example` precisa
ser substituído por uma chave válida antes de iniciar login.

## Cookie e ciclo da sessão

`libris_session` é `HttpOnly`, `SameSite=Lax`, `Secure` em HTTPS e tem `Path=/`
(a sessão também protege serviços BFF fora de `/admin`). Seu conteúdo é somente
o ID aleatório, não tokens. A recuperação valida formato, existência, expiração,
revogação, integridade GCM, emissor e sujeito. Falha de leitura não cria sessão
substituta. Logout revoga o registro local antes do redirect de logout do
Keycloak e remove os cookies locais. Tokens de acesso são renovados em
transação com bloqueio `FOR UPDATE`, serializando renovações concorrentes; se a
renovação falhar, a sessão é revogada. Um 401 da API também revoga a sessão.
Expiração da sessão administrativa (`WEB_SESSION_SECONDS`, máximo de 30 dias)
é independente da expiração curta do access token.

## Configuração

O processo Next.js precisa de:

- `WEB_SESSION_DATABASE_URL`: PostgreSQL acessível pelo Next. Local:
  `postgresql://libris:...@localhost:5432/libris`; no Compose atual, o serviço
  PostgreSQL chama-se `db`, portanto o hostname interno é `db` (em uma
  implantação cujo serviço se chama `postgres`, use `postgres`).
- `WEB_SESSION_KEYS`: JSON das chaves AES-256 em Base64.
- `WEB_SESSION_ACTIVE_KEY`: ID da chave ativa, presente no JSON.
- `WEB_SESSION_SECONDS`: duração da sessão administrativa em segundos; padrão
  28800, limitado a 30 dias.
- `OIDC_ISSUER`, `OIDC_CLIENT_ID`, `OIDC_CLIENT_SECRET` e `APP_ORIGIN`, conforme
  a configuração Keycloak existente. Segredos permanecem somente no ambiente
  do servidor e arquivos `.env.local` ignorados pelo Git.

O repositório ainda não tem serviço nem Dockerfile para executar o Next.js no
Compose. Para rodar a web em container, injete essas mesmas variáveis no
container; use `db` como hostname quando compartilhar a rede do Compose. Não
exponha `WEB_SESSION_KEYS` ou o segredo OIDC em variáveis `NEXT_PUBLIC_*`.

## Migração e limpeza

Para desenvolvimento local, copie `libris-web/.env.example` para
`libris-web/.env.local`, substitua os placeholders e monte a chave AES-256
aleatória no formato indicado. Na pasta `libris-web`, execute:

```sh
npm run session:migrate
npm run session:prune
```

A migração é idempotente. O prune remove em lotes de até 5.000 registros
expirados ou revogados há mais de 30 dias; ele pode ser agendado pelo operador.
Não remove sessões válidas. O script não cria agendamento autônomo.

## Testes e limites conhecidos

`npm run test:session` exige `SESSION_TEST_DATABASE_URL` apontando a um banco
local com `test` no nome, já migrado. O teste exerce inserção/leitura/revogação
no PostgreSQL real e verifica que o ciphertext não contém o token. Não use um
banco de produção. As sessões OIDC iniciadas ainda usam cookie de transação
temporário `HttpOnly` protegido por `state`/PKCE, não a tabela
`libris_web.auth_transactions`; essa persistência de transações não faz parte
do mecanismo de sessão implementado. Logout de sessão local é feito antes do
redirect Keycloak; disponibilidade do banco é necessária para registrar a
revogação durável.
