from fastapi import FastAPI

from api.cataloging.workspaces.router import router as workspaces_router

app = FastAPI(title="Libris API")
app.include_router(workspaces_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
