from typing import Any
from uuid import UUID, uuid4
from fastapi import HTTPException
from sqlalchemy import delete as sql_delete, func, select
from sqlalchemy.orm import Session
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision, WorkspaceRevisionProfile
from api.cataloging.profiles.models import CatalogingProfile, CatalogingProfileVersion
from api.cataloging.workspaces.schemas import WorkspaceContent, WorkspaceCreate, WorkspaceList, WorkspaceSummary


def create(session: Session, data: WorkspaceCreate, identity_id: str) -> UUID:
    binding = data.profiles[0]
    profile = session.get(CatalogingProfile, binding.profile_id)
    version = session.get(CatalogingProfileVersion, (binding.profile_id, binding.profile_version))
    if profile is None or version is None:
        raise HTTPException(status_code=422, detail='Perfil ou versão não encontrado')
    if profile.entity_type != 'work':
        raise HTTPException(status_code=422, detail='O perfil da entidade raiz deve ser do tipo work')
    workspace_id = uuid4()
    session.add(Workspace(id=workspace_id, owner_id=identity_id, current_revision=1))
    session.add(WorkspaceRevision(workspace_id=workspace_id, revision_no=1, content=data.content, author_id=identity_id))
    session.add(WorkspaceRevisionProfile(workspace_id=workspace_id, revision_no=1, entity_key=binding.entity_key,
                                        profile_id=binding.profile_id, profile_version=binding.profile_version))
    session.commit()
    return workspace_id


def list_workspaces(session: Session, identity_id: str, limit: int, offset: int) -> WorkspaceList:
    owner = Workspace.owner_id == identity_id
    total = session.scalar(select(func.count()).select_from(Workspace).where(owner))
    rows = session.execute(
        select(Workspace.id, Workspace.state, Workspace.current_revision, Workspace.created_at, Workspace.updated_at)
        .where(owner).order_by(Workspace.updated_at.desc(), Workspace.id.desc()).limit(limit).offset(offset)
    ).all()
    return WorkspaceList(items=[WorkspaceSummary(id=row.id, state=row.state, revision=row.current_revision,
        created_at=row.created_at, updated_at=row.updated_at) for row in rows], total=total, limit=limit, offset=offset)


def delete(session: Session, workspace_id: UUID, identity_id: str) -> None:
    workspace = session.scalar(select(Workspace).where(
        Workspace.id == workspace_id, Workspace.owner_id == identity_id).with_for_update())
    if workspace is None:
        raise HTTPException(status_code=404, detail="Workspace não encontrado")
    if workspace.state != "open":
        raise HTTPException(status_code=409, detail="Workspace publicado não pode ser excluído")
    session.execute(sql_delete(WorkspaceRevisionProfile).where(WorkspaceRevisionProfile.workspace_id == workspace_id))
    session.execute(sql_delete(WorkspaceRevision).where(WorkspaceRevision.workspace_id == workspace_id))
    session.delete(workspace)
    session.commit()


def get(session: Session, workspace_id: UUID) -> WorkspaceContent:
    row = session.execute(select(Workspace, WorkspaceRevision).join(
        WorkspaceRevision, (WorkspaceRevision.workspace_id == Workspace.id) &
        (WorkspaceRevision.revision_no == Workspace.current_revision)).where(Workspace.id == workspace_id)).first()
    if row is None:
        raise HTTPException(status_code=404, detail="Workspace não encontrado")
    workspace, revision = row
    profiles = session.scalars(select(WorkspaceRevisionProfile).where(
        WorkspaceRevisionProfile.workspace_id == workspace_id, WorkspaceRevisionProfile.revision_no == workspace.current_revision)).all()
    return WorkspaceContent(id=workspace_id, revision=workspace.current_revision, content=revision.content,
        profiles=[{"entity_key": p.entity_key, "profile_id": p.profile_id, "profile_version": p.profile_version} for p in profiles])


def update(session: Session, workspace_id: UUID, content: dict[str, Any], if_match: str | None, identity_id: str) -> int:
    if if_match is None:
        raise HTTPException(status_code=428, detail="If-Match é obrigatório")
    workspace = session.scalar(select(Workspace).where(Workspace.id == workspace_id).with_for_update())
    if workspace is None:
        raise HTTPException(status_code=404, detail="Workspace não encontrado")
    if if_match != f'"{workspace.current_revision}"':
        raise HTTPException(status_code=412, detail="Revisão desatualizada")
    if workspace.state != "open":
        raise HTTPException(status_code=409, detail="Workspace publicado não pode ser alterado")
    profiles = session.scalars(select(WorkspaceRevisionProfile).where(
        WorkspaceRevisionProfile.workspace_id == workspace_id, WorkspaceRevisionProfile.revision_no == workspace.current_revision)).all()
    workspace.current_revision += 1
    session.add(WorkspaceRevision(workspace_id=workspace_id, revision_no=workspace.current_revision, content=content, author_id=identity_id))
    for profile in profiles:
        session.add(WorkspaceRevisionProfile(workspace_id=workspace_id, revision_no=workspace.current_revision,
            entity_key=profile.entity_key, profile_id=profile.profile_id, profile_version=profile.profile_version))
    session.commit()
    return workspace.current_revision
