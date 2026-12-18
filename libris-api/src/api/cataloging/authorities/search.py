"""Pesquisa paginada de autoridades agente, executada integralmente no PostgreSQL."""
import re

from sqlalchemy import and_, case, func, literal, or_, select, union_all
from sqlalchemy.orm import Session

from api.cataloging.authorities.models import (
    Agent, Authority, AuthorityIdentifier, AuthorityLabel,
    normalize_identifier, normalize_label,
)
from api.cataloging.authorities.queries import GLOBAL_SCHEMES
from api.cataloging.authorities.schemas import AgentMatchedIdentifier, AgentSearchItem, AgentSearchResult


def _like(value: str) -> str:
    return "%" + value.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _name_predicates(column, terms: list[str]):
    return and_(*(column.like(_like(term), escape="\\") for term in terms))


def _base_filters(class_uri: str | None, profile_id: str | None, status: str):
    conditions = [Authority.type == "agent", Agent.authority_id == Authority.id]
    conditions.append(Authority.status == status if status != "all" else literal(True))
    if class_uri is not None:
        conditions.append(Agent.class_uri == class_uri)
    if profile_id is not None:
        conditions.append(Agent.profile_id == profile_id)
    return conditions


def search_agents(
    session: Session, *, q: str | None, class_uri: str | None, profile_id: str | None,
    status: str, scheme: str | None, identifier: str | None, limit: int, offset: int,
) -> AgentSearchResult:
    conditions = _base_filters(class_uri, profile_id, status)
    candidates = []
    if q is not None:
        normalized = normalize_label(q)
        terms = list(dict.fromkeys(re.findall(r"[^\W_]+", normalized, flags=re.UNICODE))) or [normalized]
        column = Authority.normalized_preferred_label
        match = _name_predicates(column, terms)
        rank = case(
            (column == normalized, 2),
            (column.like(_like(normalized)[:-1], escape="\\"), 4),
            else_=6,
        )
        candidates.append(select(Authority.id.label("authority_id"), rank.label("rank"),
            literal("preferred_label").label("match_type"), Authority.preferred_label.label("matched_label"),
            literal(None).label("matched_scheme"), literal(None).label("matched_value"),
            column.label("matched_normalized"), Authority.id.label("tie_id"), literal("name").label("source"))
            .select_from(Authority).where(match))
        label_match = _name_predicates(AuthorityLabel.normalized_label, terms)
        label_rank = case(
            (AuthorityLabel.normalized_label == normalized, 3),
            (AuthorityLabel.normalized_label.like(_like(normalized)[:-1], escape="\\"), 5),
            else_=7,
        )
        candidates.append(select(AuthorityLabel.authority_id.label("authority_id"), label_rank.label("rank"),
            literal("alternative_label").label("match_type"), AuthorityLabel.label.label("matched_label"),
            literal(None).label("matched_scheme"), literal(None).label("matched_value"),
            AuthorityLabel.normalized_label.label("matched_normalized"), AuthorityLabel.id.label("tie_id"),
            literal("name").label("source"))
            .where(label_match))

    identifier_pairs: set[tuple[str, str]] = set()
    if scheme is not None and identifier is not None:
        identifier_pairs.add((scheme, normalize_identifier(scheme, identifier)))
    elif q is not None:
        # Keep scheme/value association: schemes can have different normalization semantics.
        identifier_pairs.update((item_scheme, normalize_identifier(item_scheme, q)) for item_scheme in GLOBAL_SCHEMES)
    if identifier_pairs:
        id_predicate = or_(
            *(and_(AuthorityIdentifier.scheme == s, AuthorityIdentifier.normalized_value == v)
              for s, v in identifier_pairs if v),
            *(and_(AuthorityIdentifier.scheme.not_in(GLOBAL_SCHEMES),
                   AuthorityIdentifier.normalized_value == q.strip()) for _ in [0] if q is not None),
        )
        candidates.append(select(AuthorityIdentifier.authority_id.label("authority_id"),
            literal(1).label("rank"), literal("identifier").label("match_type"),
            literal(None).label("matched_label"), AuthorityIdentifier.scheme.label("matched_scheme"),
            AuthorityIdentifier.value.label("matched_value"), AuthorityIdentifier.normalized_value.label("matched_normalized"),
            AuthorityIdentifier.id.label("tie_id"), literal("identifier").label("source")).where(id_predicate))

    base = select(Authority.id.label("authority_id"), Authority.preferred_label,
        Authority.normalized_preferred_label, Authority.status, Authority.current_revision,
        Agent.class_uri, Agent.profile_id, Agent.profile_version).select_from(Authority).join(
        Agent, Agent.authority_id == Authority.id).where(*conditions).cte("agent_base")
    if candidates:
        matches = union_all(*candidates).cte("agent_matches")
        # A free-text query searches names OR identifiers. It becomes an AND
        # only when the caller explicitly supplies q together with an exact
        # scheme/identifier filter.
        required_sources = 2 if q is not None and scheme is not None and identifier is not None else 1
        eligible_ids = select(matches.c.authority_id).group_by(matches.c.authority_id).having(
            func.count(func.distinct(matches.c.source)) == required_sources)
        ranked = select(matches.c.authority_id, matches.c.rank, matches.c.match_type,
            matches.c.matched_label, matches.c.matched_scheme, matches.c.matched_value,
            func.row_number().over(partition_by=matches.c.authority_id,
                order_by=(matches.c.rank, matches.c.matched_normalized, matches.c.tie_id)).label("rn")).where(
                    matches.c.authority_id.in_(eligible_ids)).cte("ranked_matches")
        result = select(base).join(ranked, ranked.c.authority_id == base.c.authority_id).where(ranked.c.rn == 1)
        total = session.scalar(select(func.count()).select_from(base.join(ranked,
            ranked.c.authority_id == base.c.authority_id)).where(ranked.c.rn == 1)) or 0
        stmt = result.add_columns(ranked.c.match_type, ranked.c.matched_label,
            ranked.c.matched_scheme, ranked.c.matched_value, ranked.c.rank).order_by(
                ranked.c.rank, base.c.normalized_preferred_label, base.c.authority_id)
    else:
        total = session.scalar(select(func.count()).select_from(base)) or 0
        stmt = select(base, literal(None).label("match_type"), literal(None).label("matched_label"),
            literal(None).label("matched_scheme"), literal(None).label("matched_value"),
            literal(None).label("rank")).order_by(base.c.normalized_preferred_label, base.c.authority_id)
    rows = session.execute(stmt.limit(limit).offset(offset)).all()
    items = []
    for row in rows:
        data = row._mapping
        matched_identifier = (AgentMatchedIdentifier(scheme=data["matched_scheme"], value=data["matched_value"])
                              if data["match_type"] == "identifier" else None)
        items.append(AgentSearchItem(id=data["authority_id"], preferred_label=data["preferred_label"],
            class_uri=data["class_uri"], profile_id=data["profile_id"], profile_version=data["profile_version"],
            status=data["status"], current_revision=data["current_revision"], matched_label=data["matched_label"],
            match_type=data["match_type"], matched_identifier=matched_identifier))
    return AgentSearchResult(items=items, total=total, limit=limit, offset=offset)
