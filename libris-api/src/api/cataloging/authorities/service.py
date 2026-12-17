"""Serviços internos de agentes. O chamador controla commit/rollback da transação."""
from collections.abc import Collection
from dataclasses import dataclass
from datetime import datetime, timezone
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from api.cataloging.authorities.commands import CreateAgentCommand, UpdateAgentCommand
from api.cataloging.authorities.exceptions import (
    AuthorityError, AuthorityIdentifierConflictError, AuthorityInactiveError,
    AuthorityIntegrityError, AuthorityNotFoundError, AuthorityRevisionConflictError,
)
from api.cataloging.authorities.models import Agent, Authority, AuthorityIdentifier, AuthorityLabel, normalize_identifier, normalize_label
from api.cataloging.authorities.queries import find_identifier_conflicts, get_agent_by_id, get_agents_by_ids
from api.cataloging.authorities.validation import validate_agent_command


@dataclass(frozen=True, slots=True)
class AgentReference:
    id: UUID
    preferred_label: str
    class_uri: str
    status: str


def _translate_integrity(error: IntegrityError) -> AuthorityError | None:
    diag = getattr(getattr(error.orig, "diag", None), "constraint_name", None)
    if diag == "uq_authority_identifiers_known_global":
        return AuthorityIdentifierConflictError("Identificador global já está em uso.", details={"constraint": diag})
    if diag == "uq_authority_labels_identity":
        from api.cataloging.authorities.exceptions import AuthorityValidationError, ValidationIssue
        return AuthorityValidationError([ValidationIssue("duplicate_label", "/labels", "Forma variante repetida no registro.")])
    if diag == "uq_authority_identifiers_authority_scheme_value":
        from api.cataloging.authorities.exceptions import AuthorityValidationError, ValidationIssue
        return AuthorityValidationError([ValidationIssue("duplicate_identifier", "/identifiers", "Identificador repetido no registro.")])
    return None


def _flush(session: Session) -> None:
    try:
        session.flush()
    except IntegrityError as error:
        translated = _translate_integrity(error)
        if translated is not None:
            raise translated from error
        raise AuthorityIntegrityError("Falha de integridade ao persistir autoridade.") from error


def _new_label(item) -> AuthorityLabel:
    return AuthorityLabel(label=item.label, label_type=item.label_type, language=item.language)


def _new_identifier(item) -> AuthorityIdentifier:
    return AuthorityIdentifier(scheme=item.scheme.strip().casefold(), value=item.value, uri=item.uri)


def create_agent(session: Session, data: CreateAgentCommand, user_id: UUID) -> Authority:
    preferred, class_uri, content = validate_agent_command(data)
    conflicts = find_identifier_conflicts(session, {(i.scheme.strip().casefold(), normalize_identifier(i.scheme, i.value)) for i in data.identifiers})
    if conflicts:
        raise AuthorityIdentifierConflictError("Identificador global já está em uso.", details={"identifiers": sorted(conflicts)})
    authority = Authority(type="agent", preferred_label=preferred, status="active", current_revision=1,
                          created_by_id=user_id, updated_by_id=user_id)
    authority.agent = Agent(class_uri=class_uri, sort_label=data.sort_label, content=content)
    authority.labels = [_new_label(item) for item in data.labels]
    authority.identifiers = [_new_identifier(item) for item in data.identifiers]
    session.add(authority)
    _flush(session)
    # Explicitly loaded already by object graph; expire-on-commit is left to caller's session policy.
    return authority


def get_agent(session: Session, agent_id: UUID, *, include_inactive: bool = False) -> Authority:
    authority = get_agent_by_id(session, agent_id)
    if authority is None:
        raise AuthorityNotFoundError("Agente não encontrado.", details={"id": str(agent_id)})
    if authority.status != "active" and not include_inactive:
        raise AuthorityInactiveError("Agente inativo.", details={"id": str(agent_id)})
    return authority


def _sync_labels(authority: Authority, inputs) -> None:
    existing = {(x.label_type, x.normalized_label, x.language): x for x in authority.labels}
    desired = {(x.label_type, normalize_label(x.label), x.language): x for x in inputs}
    for key, obj in list(existing.items()):
        if key not in desired:
            authority.labels.remove(obj)
    for key, item in desired.items():
        if key in existing:
            existing[key].label = item.label
        else:
            authority.labels.append(_new_label(item))


def _sync_identifiers(authority: Authority, inputs) -> None:
    existing = {(x.scheme, x.normalized_value): x for x in authority.identifiers}
    desired = {(x.scheme.strip().casefold(), normalize_identifier(x.scheme, x.value)): x for x in inputs}
    for key, obj in list(existing.items()):
        if key not in desired:
            authority.identifiers.remove(obj)
    for key, item in desired.items():
        if key in existing:
            existing[key].value, existing[key].uri = item.value, item.uri
        else:
            authority.identifiers.append(_new_identifier(item))


def update_agent(session: Session, agent_id: UUID, data: UpdateAgentCommand, user_id: UUID, expected_revision: int) -> Authority:
    # populate_existing evita aceitar estado antigo da identity map; o lock serializa escritores até o fim da transação.
    authority = session.scalar(select(Authority).join(Authority.agent).where(
        Authority.id == agent_id, Authority.type == "agent").with_for_update().execution_options(populate_existing=True))
    if authority is None:
        raise AuthorityNotFoundError("Agente não encontrado.", details={"id": str(agent_id)})
    if authority.status != "active":
        raise AuthorityInactiveError("Agente inativo.", details={"id": str(agent_id)})
    if authority.current_revision != expected_revision:
        raise AuthorityRevisionConflictError("A revisão do agente foi alterada.", details={"expected": expected_revision, "current": authority.current_revision})
    preferred, class_uri, content = validate_agent_command(data)
    conflicts = find_identifier_conflicts(session, {(i.scheme.strip().casefold(), normalize_identifier(i.scheme, i.value)) for i in data.identifiers}, agent_id)
    if conflicts:
        raise AuthorityIdentifierConflictError("Identificador global já está em uso.", details={"identifiers": sorted(conflicts)})
    agent = session.scalar(select(Agent).where(Agent.authority_id == agent_id))
    # Explicitly refresh collections while still holding the row lock.
    session.refresh(authority, attribute_names=["labels", "identifiers"])
    agent.class_uri, agent.sort_label, agent.content = class_uri, data.sort_label, content
    authority.preferred_label = preferred
    _sync_labels(authority, data.labels)
    _sync_identifiers(authority, data.identifiers)
    authority.current_revision += 1
    authority.updated_by_id = user_id
    authority.updated_at = datetime.now(timezone.utc)
    _flush(session)
    return get_agent_by_id(session, agent_id) or authority


def resolve_agents(session: Session, agent_ids: Collection[UUID], *, include_inactive: bool = True) -> dict[UUID, AgentReference]:
    rows = get_agents_by_ids(session, agent_ids)
    return {row.id: AgentReference(row.id, row.preferred_label, row.class_uri, row.status)
            for row in rows if include_inactive or row.status == "active"}
