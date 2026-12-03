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
