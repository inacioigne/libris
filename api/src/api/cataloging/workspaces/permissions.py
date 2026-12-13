"""Escopo de propriedade dos workspaces bibliográficos."""
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.sql import ColumnElement

from api.cataloging.workspaces.models import Workspace


def workspace_owner_filter(identity_id: str) -> ColumnElement[bool]:
    return Workspace.owner_id == identity_id


def workspace_not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Workspace não encontrado")


def get_owned_workspace(
    session: Session,
    workspace_id: UUID,
    identity_id: str,
    *,
    for_update: bool = False,
) -> Workspace:
    query = select(Workspace).where(Workspace.id == workspace_id, workspace_owner_filter(identity_id))
    if for_update:
        query = query.with_for_update()
    workspace = session.scalar(query)
    if workspace is None:
        raise workspace_not_found()
    return workspace
