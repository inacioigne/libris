from fastapi import FastAPI

from api.drafts import router as drafts_router

app = FastAPI(title="Libris API")
app.include_router(drafts_router)


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
