from typing import Any
from uuid import UUID, uuid4
from fastapi import HTTPException
from sqlalchemy import delete as sql_delete, func, select
from sqlalchemy.orm import Session, aliased
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision, WorkspaceRevisionProfile
from api.cataloging.schema.models import CatalogingProfile, CatalogingProfileVersion
from api.cataloging.workspaces.permissions import get_owned_workspace, workspace_not_found, workspace_owner_filter
from api.cataloging.workspaces.schemas import WorkspaceContent, WorkspaceCreate, WorkspaceList, WorkspaceSummary
from api.cataloging.workspaces.publication_queries import records_for_workspace
from api.cataloging.workspaces.publication import authors, main_title
from api.users.models import User
from api.users.schemas import UserSummary
from api.cataloging.schema.files import DefinitionNotFound, InvalidDefinitionError
from api.cataloging.schema.service import get_template


def create(session: Session, data: WorkspaceCreate, user_id: UUID) -> UUID:
    binding = data.profiles[0]
    profile = session.get(CatalogingProfile, binding.profile_id)
    version = session.get(CatalogingProfileVersion, (binding.profile_id, binding.profile_version))
    if profile is None or version is None:
        raise HTTPException(status_code=422, detail='Perfil ou versão não encontrado')
    if profile.entity_type != 'work':
        raise HTTPException(status_code=422, detail='O perfil da entidade raiz deve ser do tipo work')
    template_id, template_version = data.template_id, data.template_version
    if (template_id is None) != (template_version is None):
        raise HTTPException(status_code=422, detail='Template e versão devem ser informados juntos')
    if template_id is not None:
        try:
            template = get_template(template_id, template_version)
        except DefinitionNotFound:
            raise HTTPException(status_code=422, detail='Template ou versão não encontrado') from None
        except InvalidDefinitionError:
            raise HTTPException(status_code=422, detail='Template incompatível ou inválido') from None
        if template.get('entity_type', 'work') != 'work':
            raise HTTPException(status_code=422, detail='O template do workspace deve ser do tipo work')
        template_profile_id = template.get('profile_id') or (template.get('profile') or {}).get('id')
        template_profile_version = template.get('profile_version') or (template.get('profile') or {}).get('version')
        if (template_profile_id, template_profile_version) != (binding.profile_id, binding.profile_version):
            raise HTTPException(status_code=422, detail='O perfil não corresponde ao template')
    workspace_id = uuid4()
    session.add(Workspace(id=workspace_id, created_by_id=user_id, owner_id=user_id, current_revision=1))
    session.add(WorkspaceRevision(workspace_id=workspace_id, revision_no=1, content=data.content, author_id=user_id))
    session.add(WorkspaceRevisionProfile(workspace_id=workspace_id, revision_no=1, entity_key=binding.entity_key,
                                        profile_id=binding.profile_id, profile_version=binding.profile_version,
                                        template_id=template_id, template_version=template_version))
    session.commit()
    return workspace_id


def list_workspaces(session: Session, user_id: UUID, limit: int, offset: int) -> WorkspaceList:
    owner = workspace_owner_filter(user_id)
    total = session.scalar(select(func.count()).select_from(Workspace).where(owner))
    creator = aliased(User, name="creator")
    owner_user = aliased(User, name="owner_user")
    author = aliased(User, name="revision_author")
    rows = session.execute(
        select(
            Workspace.id, Workspace.state, Workspace.current_revision, WorkspaceRevision.valid, Workspace.created_at, Workspace.updated_at,
            WorkspaceRevision.content["title"], WorkspaceRevision.content["contributions"],
            creator.id, creator.display_name, creator.picture_url,
            owner_user.id, owner_user.display_name, owner_user.picture_url,
            author.id, author.display_name, author.picture_url,
            WorkspaceRevisionProfile.template_id, WorkspaceRevisionProfile.template_version,
        )
        .join(WorkspaceRevision, (WorkspaceRevision.workspace_id == Workspace.id) &
              (WorkspaceRevision.revision_no == Workspace.current_revision))
        .join(creator, creator.id == Workspace.created_by_id)
        .join(owner_user, owner_user.id == Workspace.owner_id)
        .join(author, author.id == WorkspaceRevision.author_id)
        .outerjoin(WorkspaceRevisionProfile, (WorkspaceRevisionProfile.workspace_id == Workspace.id) &
                   (WorkspaceRevisionProfile.revision_no == Workspace.current_revision))
        .where(owner).order_by(Workspace.updated_at.desc(), Workspace.id.desc()).limit(limit).offset(offset)
    ).all()
    return WorkspaceList(items=[WorkspaceSummary(id=row[0], state=row[1], revision=row[2], valid=row[3], title=main_title({"title": row[6]}),
        authors=authors({"contributions": row[7]}),
        created_at=row[4], updated_at=row[5],
        created_by=UserSummary(id=row[8], display_name=row[9], picture_url=row[10]),
        owner=UserSummary(id=row[11], display_name=row[12], picture_url=row[13]),
        last_modified_by=UserSummary(id=row[14], display_name=row[15], picture_url=row[16]),
        template=({"id": row[17], "version": row[18]} if row[17] and row[18] else None))
        for row in rows], total=total, limit=limit, offset=offset)


def delete(session: Session, workspace_id: UUID, user_id: UUID) -> None:
    workspace = get_owned_workspace(session, workspace_id, user_id, for_update=True)
    if workspace.state != "open":
        raise HTTPException(status_code=409, detail="Workspace publicado não pode ser excluído")
    session.execute(sql_delete(WorkspaceRevisionProfile).where(WorkspaceRevisionProfile.workspace_id == workspace_id))
    session.execute(sql_delete(WorkspaceRevision).where(WorkspaceRevision.workspace_id == workspace_id))
    session.delete(workspace)
    session.commit()


def get(session: Session, workspace_id: UUID, user_id: UUID) -> WorkspaceContent:
    creator = aliased(User, name="creator")
    owner_user = aliased(User, name="owner_user")
    author = aliased(User, name="revision_author")
    row = session.execute(select(Workspace, WorkspaceRevision, creator, owner_user, author).join(
        WorkspaceRevision, (WorkspaceRevision.workspace_id == Workspace.id) &
        (WorkspaceRevision.revision_no == Workspace.current_revision))
        .join(creator, creator.id == Workspace.created_by_id)
        .join(owner_user, owner_user.id == Workspace.owner_id)
        .join(author, author.id == WorkspaceRevision.author_id)
        .where(Workspace.id == workspace_id, workspace_owner_filter(user_id))).first()
    if row is None:
        raise workspace_not_found()
    workspace, revision, creator_user, owner, last_author = row
    profiles = session.scalars(select(WorkspaceRevisionProfile).where(
        WorkspaceRevisionProfile.workspace_id == workspace_id, WorkspaceRevisionProfile.revision_no == workspace.current_revision)).all()
    return WorkspaceContent(id=workspace_id, state=workspace.state, revision=workspace.current_revision, valid=revision.valid,
        created_at=workspace.created_at, updated_at=workspace.updated_at,
        created_by=UserSummary.model_validate(creator_user), owner=UserSummary.model_validate(owner),
        last_modified_by=UserSummary.model_validate(last_author), content=revision.content,
        profiles=[{"entity_key": p.entity_key, "profile_id": p.profile_id, "profile_version": p.profile_version} for p in profiles],
        template=({"id": profiles[0].template_id, "version": profiles[0].template_version}
                  if profiles and profiles[0].template_id and profiles[0].template_version else None),
        publication_records=records_for_workspace(session, workspace_id))


def update(session: Session, workspace_id: UUID, content: dict[str, Any], if_match: str | None, user_id: UUID) -> int:
    if if_match is None:
        raise HTTPException(status_code=428, detail="If-Match é obrigatório")
    workspace = get_owned_workspace(session, workspace_id, user_id, for_update=True)
    if if_match != f'"{workspace.current_revision}"':
        raise HTTPException(status_code=412, detail="Revisão desatualizada")
    if workspace.state != "open":
        raise HTTPException(status_code=409, detail="Workspace publicado não pode ser alterado")
    profiles = session.scalars(select(WorkspaceRevisionProfile).where(
        WorkspaceRevisionProfile.workspace_id == workspace_id, WorkspaceRevisionProfile.revision_no == workspace.current_revision)).all()
    workspace.current_revision += 1
    session.add(WorkspaceRevision(workspace_id=workspace_id, revision_no=workspace.current_revision, content=content, author_id=user_id, valid=False))
    for profile in profiles:
        session.add(WorkspaceRevisionProfile(workspace_id=workspace_id, revision_no=workspace.current_revision,
            entity_key=profile.entity_key, profile_id=profile.profile_id, profile_version=profile.profile_version,
            template_id=profile.template_id, template_version=profile.template_version))
    session.commit()
    return workspace.current_revision
