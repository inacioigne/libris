from typing import Any
from uuid import UUID
from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.orm import Session
from api.cataloging.workspaces import publication, service, validation
from api.cataloging.workspaces.schemas import WorkspaceContent, WorkspaceCreate, WorkspaceCreated, WorkspaceList, WorkspaceValidation, WorkspacePublication, PublicationValidationError
from api.cataloging.templates.router import get_template
from api.cataloging.workspaces.schemas import ProfileBinding, WorkspaceFromTemplate
from api.database import get_session
from api.users.models import User
from api.users.dependencies import get_current_user

NOT_FOUND = {"description": "Workspace não encontrado ou sem acesso"}
router = APIRouter(
    prefix="/bibliographic/workspaces",
    tags=["bibliographic workspaces"],
    dependencies=[Depends(get_current_user)],
    responses={
        401: {"description": "Credencial Bearer ausente, inválida ou expirada",
              "headers": {"WWW-Authenticate": {"schema": {"type": "string"}, "example": "Bearer"}}},
        403: {"description": "Acesso negado"},
        503: {"description": "Serviço de autenticação indisponível"},
    },
)

@router.post("", status_code=status.HTTP_201_CREATED, response_model=WorkspaceCreated)
def create_workspace(data: WorkspaceCreate, response: Response, session: Session = Depends(get_session), current_user: User = Depends(get_current_user)) -> WorkspaceCreated:
    workspace_id = service.create(session, data, current_user.id)
    response.headers["Location"] = f"/bibliographic/workspaces/{workspace_id}"
    response.headers["ETag"] = '"1"'
    return WorkspaceCreated(id=workspace_id)

# @router.post("/from-template", status_code=201, response_model=WorkspaceCreated,
#              responses={404: {"description": "Template não encontrado"}})
# def create_from_template(data: WorkspaceFromTemplate, response: Response,
#                          session: Session = Depends(get_session),
#                          current_user: User = Depends(get_current_user)) -> WorkspaceCreated:
#     template = get_template(data.template_id)
#     binding = ProfileBinding(entity_key="$", profile_id=template.profile_id,
#                              profile_version=template.profile_version)
#     return create_workspace(WorkspaceCreate(content={}, profiles=[binding]), response, session, current_user)

@router.get("", response_model=WorkspaceList)
def list_workspaces(
    response: Response,
    limit: int = Query(default=20, ge=1, le=100), 
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session), 
    current_user: User = Depends(get_current_user)) -> WorkspaceList:
    result = service.list_workspaces(session, current_user.id, limit, offset)
    response.headers["Cache-Control"] = "private, no-store"
    return result

@router.get("/{workspace_id}", response_model=WorkspaceContent, responses={404: NOT_FOUND})
def read_workspace(workspace_id: UUID, response: Response, session: Session = Depends(get_session),
                   current_user: User = Depends(get_current_user)) -> WorkspaceContent:
    workspace = service.get(session, workspace_id, current_user.id)
    response.headers["ETag"] = f'"{workspace.revision}"'
    response.headers["Cache-Control"] = "private, no-store"
    return workspace

@router.put("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT,
            responses={404: NOT_FOUND,
                       409: {"description": "Workspace publicado não pode ser alterado"},
                       412: {"description": "Revisão desatualizada"},
                       428: {"description": "If-Match é obrigatório"}})
def update_workspace(workspace_id: UUID, data: dict[str, Any], response: Response,
                 if_match: str | None = Header(default=None), session: Session = Depends(get_session),
                 current_user: User = Depends(get_current_user)) -> None:
    revision = service.update(session, workspace_id, data, if_match, current_user.id)
    response.headers["ETag"] = f'"{revision}"'

@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT,
               responses={404: NOT_FOUND,
                          409: {"description": "Workspace publicado não pode ser excluído"}})
def delete_workspace(workspace_id: UUID, session: Session = Depends(get_session),
                     current_user: User = Depends(get_current_user)) -> None:
    service.delete(session, workspace_id, current_user.id)

@router.post("/{workspace_id}/validation", response_model=WorkspaceValidation,
             responses={404: NOT_FOUND,
                        503: {"description": "Serviço de autenticação indisponível ou perfil indisponível ou inválido"}})
def validate_workspace(workspace_id: UUID, session: Session = Depends(get_session),
                       current_user: User = Depends(get_current_user)) -> WorkspaceValidation:
    return validation.validate(session, workspace_id, current_user.id)


@router.post("/{workspace_id}/publication", status_code=status.HTTP_201_CREATED, response_model=WorkspacePublication,
             responses={200: {"model": WorkspacePublication, "description": "Publicação já realizada"},
                        404: NOT_FOUND,
                        409: {"description": "Conflito ou publicação não suportada"},
                        422: {"model": PublicationValidationError, "description": "Revisão inválida (erros e avisos)"},
                        503: {"description": "Serviço de autenticação indisponível ou perfil indisponível, inválido ou incompatível"}})
def publish_workspace(workspace_id: UUID, response: Response, session: Session = Depends(get_session),
                      current_user: User = Depends(get_current_user)) -> WorkspacePublication:
    result, created = publication.publish(session, workspace_id, current_user.id)
    response.headers["Cache-Control"] = "private, no-store"
    if not created:
        response.status_code = status.HTTP_200_OK
    return result
