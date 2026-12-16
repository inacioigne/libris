"""Validação de conteúdo persistido segundo perfis de catalogação."""
from typing import Any
from uuid import UUID

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.cataloging.schema.import_profile import validate_definition
from api.cataloging.schema.models import CatalogingProfileVersion
from api.cataloging.workspaces.models import Workspace, WorkspaceRevision, WorkspaceRevisionProfile
from api.cataloging.workspaces.permissions import workspace_not_found, workspace_owner_filter
from api.cataloging.workspaces.schemas import ValidationIssue, ValidationProfile, WorkspaceValidation


def _pointer(base: str, part: str | int) -> str:
    return base + '/' + str(part).replace('~', '~0').replace('/', '~1')


def _fields(fields: list[dict], content: dict, path: str, issues: list[ValidationIssue]) -> None:
    for field in fields:
        field_path = _pointer(path, field['id'])
        value = content.get(field['id'])
        values = value if isinstance(value, list) else ([] if value is None else [value])
        present = [v for v in values if v is not None and not (isinstance(v, str) and not v.strip())]
        if field.get('required_on_publish') and not present:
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
                    _fields(field.get('fields', []), item, item_path, issues)
            elif kind in ('literal', 'reference') and not isinstance(item, str):
                issues.append(ValidationIssue(code='type', message='Esperado um texto.', field=item_path))


def _profile_sections(definition: dict) -> list[dict]:
    """Expose both historical section profiles and current field-tree profiles to validation."""
    if isinstance(definition.get('sections'), list):
        return definition['sections']

    def convert(fields: dict) -> list[dict]:
        converted = []
        for field_id, field in fields.items():
            entry = {'id': field_id, **field,
                     'required_on_publish': field.get('min_occurs_on_publish', 0) > 0}
            if isinstance(field.get('fields'), dict):
                entry['fields'] = convert(field['fields'])
            converted.append(entry)
        return converted

    return [{'id': 'profile-fields', 'fields': convert(definition.get('fields', {}))}]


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
    profiles: list[ValidationProfile] = []
    for row in rows:
        try:
            definition = validate_definition(row.definition)
            if definition['id'] != row.profile_id or definition['version'] != row.profile_version:
                raise ValueError('Identidade do perfil inconsistente')
            if any(field.get('value_type') not in ('literal', 'reference', 'resource')
                   for section in definition['sections'] for field in section['fields']):
                raise ValueError('Tipo de campo inválido')
        except (ValueError, TypeError, KeyError):
            raise HTTPException(status_code=503, detail='Perfil da revisão indisponível ou inválido') from None
        profiles.append(ValidationProfile(entity_key=row.entity_key, profile_id=row.profile_id, profile_version=row.profile_version))
        entity = row.content if row.entity_key == '$' else row.content.get(row.entity_key)
        path = '' if row.entity_key == '$' else _pointer('', row.entity_key)
        if not isinstance(entity, dict):
            issues.append(ValidationIssue(code='type', message='Esperado um objeto.', field=path or '/'))
            continue
        for section in _profile_sections(definition):
            _fields(section['fields'], entity, path, issues)
    return WorkspaceValidation(workspace_id=workspace_id, revision=rows[0].revision_no,
                               profiles=profiles, valid=not issues, errors=issues, warnings=[]), rows[0].content


def validate(session: Session, workspace_id: UUID, user_id: UUID) -> WorkspaceValidation:
    return validate_snapshot(session, workspace_id, user_id)[0]
