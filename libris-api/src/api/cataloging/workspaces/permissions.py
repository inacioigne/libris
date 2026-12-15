"""Escopo de propriedade dos workspaces bibliográficos."""
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session
from sqlalchemy.sql import ColumnElement

from api.cataloging.workspaces.models import Workspace


def workspace_owner_filter(user_id: UUID) -> ColumnElement[bool]:
    return Workspace.owner_id == user_id


def workspace_not_found() -> HTTPException:
    return HTTPException(status_code=404, detail="Workspace não encontrado")


def get_owned_workspace(
    session: Session,
    workspace_id: UUID,
    user_id: UUID,
    *,
    for_update: bool = False,
) -> Workspace:
    query = select(Workspace).where(Workspace.id == workspace_id, workspace_owner_filter(user_id))
    if for_update:
        query = query.with_for_update()
    workspace = session.scalar(query)
    if workspace is None:
        raise workspace_not_found()
    return workspace
