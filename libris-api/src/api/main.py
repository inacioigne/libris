from fastapi import FastAPI

from api.cataloging.works.router import router as works_router, instances_router
from api.cataloging.schema.router import router as profiles_router
from api.cataloging.vocabularies.router import router as vocabularies_router
from api.cataloging.workspaces.router import router as workspaces_router
from api.cataloging.authorities.router import router as agents_router
# from api.cataloging.templates.router import router as cataloging_templates_router

from api.users.router import router as users_router

app = FastAPI(title="Libris API")
app.include_router(users_router)
app.include_router(workspaces_router)
app.include_router(agents_router)
app.include_router(works_router)
app.include_router(instances_router)
app.include_router(profiles_router)
app.include_router(vocabularies_router)
# app.include_router(cataloging_templates_router)  


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
