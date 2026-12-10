from typing import Any
from uuid import UUID
from fastapi import APIRouter, Depends, Header, Query, Response, status
from sqlalchemy.orm import Session
from api.cataloging.workspaces import publication, service, validation
from api.cataloging.workspaces.schemas import WorkspaceContent, WorkspaceCreate, WorkspaceCreated, WorkspaceList, WorkspaceValidation, WorkspacePublication, PublicationValidationError
from api.database import get_session
from api.auth import Identity, authenticated_identity

router = APIRouter(prefix="/bibliographic/workspaces", tags=["bibliographic workspaces"])

@router.post("", status_code=status.HTTP_201_CREATED, response_model=WorkspaceCreated)
def create_workspace(data: WorkspaceCreate, response: Response, session: Session = Depends(get_session), identity: Identity = Depends(authenticated_identity)) -> WorkspaceCreated:
    workspace_id = service.create(session, data, identity.id)
    response.headers["Location"] = f"/bibliographic/workspaces/{workspace_id}"
    response.headers["ETag"] = '"1"'
    return WorkspaceCreated(id=workspace_id)

@router.get("", response_model=WorkspaceList)
def list_workspaces(limit: int = Query(default=20, ge=1, le=100), offset: int = Query(default=0, ge=0),
                    session: Session = Depends(get_session), identity: Identity = Depends(authenticated_identity)) -> WorkspaceList:
    return service.list_workspaces(session, identity.id, limit, offset)

@router.get("/{workspace_id}", response_model=WorkspaceContent)
def read_workspace(workspace_id: UUID, response: Response, session: Session = Depends(get_session)) -> WorkspaceContent:
    workspace = service.get(session, workspace_id)
    response.headers["ETag"] = f'"{workspace.revision}"'
    return workspace

@router.put("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT)
def update_workspace(workspace_id: UUID, data: dict[str, Any], response: Response,
                 if_match: str | None = Header(default=None), session: Session = Depends(get_session),
                 identity: Identity = Depends(authenticated_identity)) -> None:
    revision = service.update(session, workspace_id, data, if_match, identity.id)
    response.headers["ETag"] = f'"{revision}"'

@router.delete("/{workspace_id}", status_code=status.HTTP_204_NO_CONTENT,
               responses={404: {"description": "Workspace não encontrado ou sem acesso"},
                          409: {"description": "Workspace publicado não pode ser excluído"}})
def delete_workspace(workspace_id: UUID, session: Session = Depends(get_session),
                     identity: Identity = Depends(authenticated_identity)) -> None:
    service.delete(session, workspace_id, identity.id)

@router.post("/{workspace_id}/validation", response_model=WorkspaceValidation,
             responses={404: {"description": "Workspace não encontrado"},
                        503: {"description": "Perfil indisponível ou inválido"}})
def validate_workspace(workspace_id: UUID, session: Session = Depends(get_session),
                       identity: Identity = Depends(authenticated_identity)) -> WorkspaceValidation:
    return validation.validate(session, workspace_id, identity.id)


@router.post("/{workspace_id}/publication", status_code=status.HTTP_201_CREATED, response_model=WorkspacePublication,
             responses={200: {"model": WorkspacePublication, "description": "Publicação já realizada"},
                        404: {"description": "Workspace não encontrado ou sem acesso"},
                        409: {"description": "Conflito ou publicação não suportada"},
                        422: {"model": PublicationValidationError, "description": "Revisão inválida (erros e avisos)"},
                        503: {"description": "Perfil indisponível, inválido ou incompatível"}})
def publish_workspace(workspace_id: UUID, response: Response, session: Session = Depends(get_session),
                      identity: Identity = Depends(authenticated_identity)) -> WorkspacePublication:
    result, created = publication.publish(session, workspace_id, identity.id)
    if not created:
        response.status_code = status.HTTP_200_OK
    return result
