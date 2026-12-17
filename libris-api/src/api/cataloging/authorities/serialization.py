"""Mapeamento explícito de autoridades ORM para documentos HTTP."""

from api.cataloging.authorities.models import Authority
from api.cataloging.authorities.schemas import (
    AgentDetail,
    AgentDocument,
    AgentIdentifierDetail,
    AgentLabelDetail,
)


def agent_detail(authority: Authority) -> AgentDetail:
    """Constrói o DTO sem expor campos internos ou serializar o ORM indiscriminadamente."""
    agent = authority.agent
    labels = sorted(
        authority.labels,
        key=lambda item: (item.label, item.label_type, item.language or "", str(item.id)),
    )
    identifiers = sorted(
        authority.identifiers,
        key=lambda item: (item.scheme, item.value, item.uri or "", str(item.id)),
    )
    return AgentDetail(
        id=authority.id,
        type="agent",
        class_uri=agent.class_uri,
        profile_id=agent.profile_id,
        profile_version=agent.profile_version,
        status=authority.status,
        current_revision=authority.current_revision,
        data=AgentDocument(
            preferred_label=authority.preferred_label,
            sort_label=agent.sort_label,
            content=agent.content,
            labels=[
                AgentLabelDetail(label=item.label, label_type=item.label_type, language=item.language)
                for item in labels
            ],
            identifiers=[
                AgentIdentifierDetail(scheme=item.scheme, value=item.value, uri=item.uri)
                for item in identifiers
            ],
        ),
        created_at=authority.created_at,
        updated_at=authority.updated_at,
    )
