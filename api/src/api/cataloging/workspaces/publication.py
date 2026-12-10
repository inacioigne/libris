"""Publicação atômica da revisão corrente de um workspace."""
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.cataloging.workspaces import validation
from api.cataloging.workspaces.models import Workspace, WorkspacePublicationRecord
from api.cataloging.workspaces.schemas import PublicationRecord, WorkspacePublication
from api.cataloging.works.models import Work, WorkBibliographicContent


def _single(value):
    return value[0] if isinstance(value, list) and value else value


def publish(session: Session, workspace_id: UUID, identity_id: str) -> tuple[WorkspacePublication, bool]:
    try:
        workspace = session.scalar(select(Workspace).where(
            Workspace.id == workspace_id, Workspace.owner_id == identity_id).with_for_update())
        if workspace is None:
            raise HTTPException(404, detail='Workspace não encontrado')
        if workspace.state == 'published':
            records = session.scalars(select(WorkspacePublicationRecord).where(
                WorkspacePublicationRecord.workspace_id == workspace_id).order_by(WorkspacePublicationRecord.entity_key)).all()
            if not records or any(r.revision_no != workspace.current_revision for r in records):
                raise HTTPException(409, detail='Resultado da publicação indisponível')
            return WorkspacePublication(workspace_id=workspace_id, revision=records[0].revision_no,
                records=[PublicationRecord(entity_key=r.entity_key, entity_type=r.entity_type, id=r.work_id) for r in records]), False

        result, content = validation.validate_snapshot(session, workspace_id, identity_id)
        if not result.valid:
            raise HTTPException(422, detail=result.model_dump(mode='json'))
        if (len(result.profiles) != 1 or result.profiles[0].entity_key != '$'
                or (result.profiles[0].profile_id, result.profiles[0].profile_version) != ('bibframe-work-default', '1.0.0')):
            raise HTTPException(409, detail='Vínculos de publicação não suportados')
        # O contrato atual do perfil de obra usa title.main_title; aceita também
        # a forma de ocorrência única em lista admitida pelo validador.
        title = _single(content.get('title'))
        main_title = _single(title.get('main_title')) if isinstance(title, dict) else None
        if not isinstance(main_title, str) or not main_title.strip():
            raise HTTPException(503, detail='Perfil da revisão incompatível com a publicação')
        work_id = uuid4()
        session.add(Work(id=work_id, preferred_title=main_title))
        session.flush()
        session.add(WorkBibliographicContent(work_id=work_id, content=content))
        session.add(WorkspacePublicationRecord(workspace_id=workspace_id, revision_no=result.revision,
                                               entity_key='$', entity_type='work', work_id=work_id))
        workspace.state = 'published'
        session.commit()
        return WorkspacePublication(workspace_id=workspace_id, revision=result.revision,
            records=[PublicationRecord(entity_key='$', entity_type='work', id=work_id)]), True
    except Exception:
        session.rollback()
        raise
