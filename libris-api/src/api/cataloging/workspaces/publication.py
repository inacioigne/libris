"""Publicação atômica da revisão corrente de um workspace."""
from uuid import UUID, uuid4

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from api.cataloging.workspaces import validation
from api.cataloging.workspaces.models import WorkspacePublicationRecord, WorkspaceRevision
from api.cataloging.workspaces.publication_queries import records_for_workspace
from api.cataloging.workspaces.permissions import get_owned_workspace
from api.cataloging.workspaces.schemas import PublicationRecord, WorkspacePublication
from api.cataloging.works.models import Work, WorkBibliographicContent, WorkContribution


def _single(value):
    return value[0] if isinstance(value, list) and value else value


def main_title(content):
    """Retorna o título principal nas formas de ocorrência aceitas pelo perfil."""
    title = _single(content.get('title')) if isinstance(content, dict) else None
    value = _single(title.get('main_title')) if isinstance(title, dict) else None
    return value if isinstance(value, str) and value.strip() else None


def authors(content):
    """Extrai referências de agente das contribuições da revisão corrente."""
    if not isinstance(content, dict):
        return []
    contributions = content.get('contributions')
    entries = contributions if isinstance(contributions, list) else [contributions]
    result = []
    for entry in entries:
        agent = _single(entry.get('agent')) if isinstance(entry, dict) else None
        if isinstance(agent, str) and agent.strip() and agent not in result:
            result.append(agent)
    return result


def _publication_adapter(profile):
    """Seleciona somente adaptadores de publicação explicitamente suportados."""
    if profile.entity_key != '$' or profile.profile_id != 'bibframe-work-default':
        return None
    return {
        '1.0.0': _legacy_work,
        '2.0.0': _bibframe_work_v2,
    }.get(profile.profile_version)


def _legacy_work(content):
    # O profile histórico não declara contribuições; preservar o comportamento.
    return main_title(content), []


def _bibframe_work_v2(content):
    contributions = content.get('contributions', []) if isinstance(content, dict) else []
    entries = contributions if isinstance(contributions, list) else [contributions]
    rows = []
    for position, entry in enumerate(entries):
        if not isinstance(entry, dict):
            continue  # validate_snapshot() rejeita este formato antes do adaptador.
        agent = _single(entry.get('agent'))
        roles = entry.get('roles', [])
        roles = roles if isinstance(roles, list) else [roles]
        if not roles:
            rows.append((agent, None, position))
        else:
            rows.extend((agent, role, position) for role in roles)
    return main_title(content), rows


def publish(session: Session, workspace_id: UUID, user_id: UUID) -> tuple[WorkspacePublication, bool]:
    try:
        workspace = get_owned_workspace(session, workspace_id, user_id, for_update=True)
        if workspace.state == 'published':
            records = session.scalars(select(WorkspacePublicationRecord).where(
                WorkspacePublicationRecord.workspace_id == workspace_id).order_by(WorkspacePublicationRecord.entity_key)).all()
            if not records or any(r.revision_no != workspace.current_revision for r in records):
                raise HTTPException(409, detail='Resultado da publicação indisponível')
            response_records = records_for_workspace(session, workspace_id)
            return WorkspacePublication(workspace_id=workspace_id, revision=records[0].revision_no,
                records=response_records), False

        revision = session.get(WorkspaceRevision, (workspace_id, workspace.current_revision))
        if revision is None or revision.valid is not True:
            raise HTTPException(422, detail='Valide a revisão corrente antes de publicar')

        result, content = validation.validate_snapshot(session, workspace_id, user_id)
        if not result.valid:
            raise HTTPException(422, detail=result.model_dump(mode='json'))
        adapter = _publication_adapter(result.profiles[0]) if len(result.profiles) == 1 else None
        if adapter is None:
            raise HTTPException(409, detail='Vínculos de publicação não suportados')
        preferred_title, contributions = adapter(content)
        if preferred_title is None:
            raise HTTPException(503, detail='Perfil da revisão incompatível com a publicação')
        work_id = uuid4()
        session.add(Work(id=work_id, preferred_title=preferred_title))
        session.flush()
        session.add(WorkBibliographicContent(work_id=work_id, content=content))
        session.add_all([WorkContribution(work_id=work_id, authority_id=UUID(agent), role_uri=role, position=position)
                         for agent, role, position in contributions])
        session.add(WorkspacePublicationRecord(workspace_id=workspace_id, revision_no=result.revision,
                                               published_by_id=user_id, published_at=func.statement_timestamp(),
                                               entity_key='$', entity_type='work', work_id=work_id))
        workspace.state = 'published'
        session.flush()
        response_records = records_for_workspace(session, workspace_id)
        response_model = WorkspacePublication(workspace_id=workspace_id, revision=result.revision,
            records=response_records)
        session.commit()
        return response_model, True
    except Exception:
        session.rollback()
        raise
