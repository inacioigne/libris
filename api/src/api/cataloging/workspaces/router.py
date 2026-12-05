from typing import Any
from uuid import UUID
from fastapi import APIRouter, Depends, Header, Response, status
from sqlalchemy.orm import Session
from api.cataloging.workspaces import service
from api.cataloging.workspaces.schemas import WorkspaceContent, WorkspaceCreated
from api.database import get_session
from api.auth import Identity, authenticated_identity

router = APIRouter(prefix="/bibliographic/workspaces", tags=["bibliographic workspaces"])

@router.post("", status_code=status.HTTP_201_CREATED, response_model=WorkspaceCreated)
def create_workspace(data: dict[str, Any], response: Response, session: Session = Depends(get_session), identity: Identity = Depends(authenticated_identity)) -> WorkspaceCreated:
    workspace_id = service.create(session, data, identity.id)
    response.headers["Location"] = f"/bibliographic/workspaces/{workspace_id}"
    response.headers["ETag"] = '"1"'
    return WorkspaceCreated(id=workspace_id)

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
