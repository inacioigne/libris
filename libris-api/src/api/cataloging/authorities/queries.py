"""Consultas reutilizáveis do módulo de autoridades."""
from collections.abc import Collection
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.orm import Session, joinedload, selectinload

from api.cataloging.authorities.models import Agent, Authority, AuthorityIdentifier

GLOBAL_SCHEMES = frozenset({"orcid", "viaf", "isni", "lccn", "wikidata", "lattes", "ror"})


def get_agent_by_id(session: Session, agent_id: UUID) -> Authority | None:
    return session.scalar(select(Authority).join(Authority.agent).where(
        Authority.id == agent_id, Authority.type == "agent").options(
        joinedload(Authority.agent), selectinload(Authority.labels), selectinload(Authority.identifiers)))


def get_agents_by_ids(session: Session, agent_ids: Collection[UUID]):
    ids = set(agent_ids)
    if not ids:
        return []
    return session.execute(select(Authority.id, Authority.preferred_label, Agent.class_uri, Authority.status)
        .join(Agent, Agent.authority_id == Authority.id).where(Authority.type == "agent", Authority.id.in_(ids))).all()


def find_identifiers(session: Session, scheme: str, normalized_value: str) -> list[AuthorityIdentifier]:
    return list(session.scalars(select(AuthorityIdentifier).where(
        AuthorityIdentifier.scheme == scheme, AuthorityIdentifier.normalized_value == normalized_value)))


def find_identifier_conflicts(session: Session, identifiers: Collection[tuple[str, str]], exclude_authority_id: UUID | None = None) -> set[tuple[str, str]]:
    pairs = {(s, v) for s, v in identifiers if s in GLOBAL_SCHEMES and v}
    if not pairs:
        return set()
    predicate = or_(*(and_(AuthorityIdentifier.scheme == scheme, AuthorityIdentifier.normalized_value == value)
                      for scheme, value in pairs))
    stmt = select(AuthorityIdentifier.scheme, AuthorityIdentifier.normalized_value).where(predicate)
    if exclude_authority_id is not None:
        stmt = stmt.where(AuthorityIdentifier.authority_id != exclude_authority_id)
    return set(session.execute(stmt).all())
