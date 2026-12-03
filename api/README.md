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
