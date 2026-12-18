"""Validação de conteúdo persistido segundo perfis de catalogação."""
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from api.cataloging.schema.import_profile import validate_definition
from api.cataloging.schema.models import CatalogingProfileVersion
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision, WorkspaceRevisionProfile
from api.cataloging.workspaces.permissions import workspace_not_found, workspace_owner_filter
from api.cataloging.workspaces.reference_validation import validate_references
from api.cataloging.workspaces.schemas import ValidationIssue, ValidationProfile, WorkspaceValidation


def _pointer(base: str, part: str | int) -> str:
    return base + '/' + str(part).replace('~', '~0').replace('/', '~1')


def _fields(fields: dict[str, dict], content: dict, path: str, issues: list[ValidationIssue]) -> None:
    for field_id, field in fields.items():
        field_path = _pointer(path, field_id)
        value = content.get(field_id)
        values = value if isinstance(value, list) else ([] if value is None else [value])
        present = [v for v in values if v is not None and not (isinstance(v, str) and not v.strip())]
        if field.get('min_occurs_on_publish', 0) > 0 and not present:
            issues.append(ValidationIssue(code='required', message='Campo obrigatório.', field=field_path))
        maximum = field.get('max_occurs')
        if maximum is not None and len(values) > maximum:
            issues.append(ValidationIssue(code='max_occurs', message=f'Máximo de {maximum} ocorrência(s).', field=field_path))
        for index, item in enumerate(values):
            item_path = _pointer(field_path, index) if isinstance(value, list) else field_path
            if item is None or (isinstance(item, str) and not item.strip()):
                continue
            kind = field.get('value_type')
            if kind == 'resource':
                if not isinstance(item, dict):
                    issues.append(ValidationIssue(code='type', message='Esperado um objeto.', field=item_path))
                else:
                    _fields(field.get('fields', {}), item, item_path, issues)
            elif kind in ('literal', 'reference') and not isinstance(item, str):
                issues.append(ValidationIssue(code='type', message='Esperado um texto.', field=item_path))


def validate_snapshot(session: Session, workspace_id: UUID, user_id: UUID) -> tuple[WorkspaceValidation, dict]:
    # Uma única consulta fixa a revisão, o conteúdo e todos os vínculos no mesmo snapshot.
    rows = session.execute(
        select(WorkspaceRevision.revision_no, WorkspaceRevision.content,
               WorkspaceRevisionProfile.entity_key, WorkspaceRevisionProfile.profile_id,
               WorkspaceRevisionProfile.profile_version, CatalogingProfileVersion.definition)
        .select_from(Workspace)
        .outerjoin(WorkspaceRevision, (WorkspaceRevision.workspace_id == Workspace.id) &
                   (WorkspaceRevision.revision_no == Workspace.current_revision))
        .outerjoin(WorkspaceRevisionProfile, (WorkspaceRevisionProfile.workspace_id == WorkspaceRevision.workspace_id) &
                   (WorkspaceRevisionProfile.revision_no == WorkspaceRevision.revision_no))
        .outerjoin(CatalogingProfileVersion, (CatalogingProfileVersion.profile_id == WorkspaceRevisionProfile.profile_id) &
                   (CatalogingProfileVersion.version == WorkspaceRevisionProfile.profile_version))
        .where(Workspace.id == workspace_id, workspace_owner_filter(user_id)).order_by(WorkspaceRevisionProfile.entity_key)
    ).all()
    if not rows or rows[0].revision_no is None:
        raise workspace_not_found()
    issues: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []
    profiles: list[ValidationProfile] = []
    for row in rows:
        try:
            definition = validate_definition(row.definition)
            if definition['id'] != row.profile_id or definition['version'] != row.profile_version:
                raise ValueError('Identidade do perfil inconsistente')
        except (ValueError, TypeError, KeyError):
            raise HTTPException(status_code=503, detail='Perfil da revisão indisponível ou inválido') from None
        profiles.append(ValidationProfile(entity_key=row.entity_key, profile_id=row.profile_id, profile_version=row.profile_version))
        entity = row.content if row.entity_key == '$' else row.content.get(row.entity_key)
        path = '' if row.entity_key == '$' else _pointer('', row.entity_key)
        if not isinstance(entity, dict):
            issues.append(ValidationIssue(code='type', message='Esperado um objeto.', field=path or '/'))
            continue
        _fields(definition['fields'], entity, path, issues)
        reference_errors, reference_warnings = validate_references(session, definition, entity, base_path=path)
        issues.extend(reference_errors)
        warnings.extend(reference_warnings)
    return WorkspaceValidation(workspace_id=workspace_id, revision=rows[0].revision_no,
                               profiles=profiles, valid=not issues, errors=issues, warnings=warnings), rows[0].content


def validate(session: Session, workspace_id: UUID, user_id: UUID) -> WorkspaceValidation:
    result, _ = validate_snapshot(session, workspace_id, user_id)
    session.execute(update(WorkspaceRevision).where(
        WorkspaceRevision.workspace_id == workspace_id,
        WorkspaceRevision.revision_no == result.revision,
    ).values(valid=result.valid))
    session.commit()
    return result
