"""Correspondências consultivas determinísticas para agentes."""
from collections import defaultdict
from typing import Any
from uuid import UUID

from sqlalchemy import exists, func, or_, select, text
from sqlalchemy.orm import Session

from api.cataloging.authorities.models import Agent, Authority, AuthorityIdentifier, AuthorityLabel, normalize_identifier, normalize_label
from api.cataloging.authorities.queries import GLOBAL_SCHEMES
from api.cataloging.authorities.schemas import AgentMatchItem, AgentMatchReason, AgentMatchResult

MESSAGES = {
    "exact_global_identifier": "Identificador global já associado a outra autoridade.",
    "exact_preferred_label": "Nome autorizado coincidente.",
    "same_birth_date": "Data de nascimento coincidente.",
    "same_foundation_date": "Data de fundação coincidente.",
    "preferred_matches_variant": "Nome autorizado corresponde a uma forma variante.",
    "variant_matches_preferred": "Forma variante corresponde ao nome autorizado.",
    "exact_variant_label": "Forma variante coincidente.",
    "similar_preferred_label": "Nome autorizado semelhante.",
    "similar_variant_label": "Forma variante semelhante.",
}


def find_agent_matches(session: Session, *, class_uri: str, document: dict[str, Any], exclude_id: UUID | None = None, limit: int = 10) -> AgentMatchResult:
    preferred = document.get("preferred_label")
    preferred_n = normalize_label(preferred) if isinstance(preferred, str) and preferred.strip() else ""
    variants = {normalize_label(x["label"]) for x in document.get("labels", []) if isinstance(x, dict) and isinstance(x.get("label"), str) and x["label"].strip()}
    identifiers = {(str(x.get("scheme", "")).strip().casefold(), normalize_identifier(str(x.get("scheme", "")), str(x.get("value", "")))) for x in document.get("identifiers", []) if isinstance(x, dict) and x.get("scheme") and x.get("value")}
    candidates: dict[UUID, set[str]] = defaultdict(set)
    similarities: dict[UUID, float] = {}
    details = {}

    # Global identifiers search every authority type and status, independent of profile/class.
    global_pairs = {(s, v) for s, v in identifiers if s in GLOBAL_SCHEMES and v}
    if global_pairs:
        predicates = [((AuthorityIdentifier.scheme == s) & (AuthorityIdentifier.normalized_value == v)) for s, v in global_pairs]
        rows = session.execute(select(Authority.id, Authority.preferred_label, Authority.status, Agent.class_uri)
            .join(AuthorityIdentifier, AuthorityIdentifier.authority_id == Authority.id)
            .outerjoin(Agent, Agent.authority_id == Authority.id).where(or_(*predicates))).all()
        for ident, label, status, uri in rows:
            if ident != exclude_id:
                candidates[ident].add("exact_global_identifier")
                details[ident] = (label, status, uri or "urn:libris:authority:non-agent")

    if preferred_n or variants:
        names = {x for x in ({preferred_n} if preferred_n else set()) | variants if x}
        pref_pred = [Authority.normalized_preferred_label == x for x in names]
        lab_pred = [AuthorityLabel.normalized_label == x for x in names]
        stmt = select(Authority.id, Authority.preferred_label, Authority.status, Agent.class_uri, Authority.normalized_preferred_label).join(Agent, Agent.authority_id == Authority.id).where(or_(*pref_pred, exists(select(1).where(AuthorityLabel.authority_id == Authority.id, or_(*lab_pred)))))
        if exclude_id is not None:
            stmt = stmt.where(Authority.id != exclude_id)
        name_rows = session.execute(stmt).all()
        matched_ids = [r[0] for r in name_rows]
        stored_labels = defaultdict(set)
        if matched_ids:
            for ident, normalized in session.execute(select(AuthorityLabel.authority_id, AuthorityLabel.normalized_label).where(AuthorityLabel.authority_id.in_(matched_ids), AuthorityLabel.normalized_label.in_(names))):
                stored_labels[ident].add(normalized)
        for ident, label, status, uri, norm in name_rows:
            details[ident] = (label, status, uri)
            reasons = candidates[ident]
            if preferred_n and norm == preferred_n:
                reasons.add("exact_preferred_label")
            if preferred_n and norm in variants:
                reasons.add("exact_preferred_label")
            if variants and norm in variants:
                reasons.add("variant_matches_preferred")
            for stored in stored_labels[ident]:
                if stored == preferred_n and preferred_n:
                    reasons.add("preferred_matches_variant")
                if stored in variants:
                    reasons.add("exact_variant_label")

    # Trigram is optional at deployment: exact matching above remains available without it.
    if preferred_n and len(preferred_n) >= 5:
        has_trgm = session.scalar(select(exists(select(1).select_from(text("pg_extension")).where(text("extname = 'pg_trgm'")))))
        if has_trgm:
            # '%' is backed by the existing GIN trigram indexes; cap SQL candidates.
            sources = []
            if len(preferred_n) >= 5:
                sources.append((Authority.normalized_preferred_label, preferred_n, "similar_preferred_label"))
            sources.extend((AuthorityLabel.normalized_label, value, "similar_variant_label") for value in variants if len(value) >= 5)
            for column, term, reason in sources:
                approximate = session.execute(select(Authority.id, Authority.preferred_label, Authority.status, Agent.class_uri, func.similarity(column, term)).join(Agent, Agent.authority_id == Authority.id).outerjoin(AuthorityLabel, AuthorityLabel.authority_id == Authority.id).where(Agent.class_uri == class_uri, column.op("%")(term)).order_by(func.similarity(column, term).desc(), Authority.id).limit(100)).all()
                for ident, label, status, uri, score in approximate:
                    if ident != exclude_id and score >= 0.75:
                        candidates[ident].add(reason)
                        similarities[ident] = max(similarities.get(ident, 0), float(score))
                        details[ident] = (label, status, uri)
        # If the migration extension is absent, exact matching remains available.

    if not candidates:
        return AgentMatchResult(items=[], has_conflicts=False, has_matches=False, has_more=False)
    ids = list(candidates)
    contents = dict(session.execute(select(Agent.authority_id, Agent.content).where(Agent.authority_id.in_(ids))).all())
    person = "Person" in class_uri
    date_key = "birth_date" if person else "foundation_date"
    supplied_date = document.get("content", {}).get(date_key) if isinstance(document.get("content"), dict) else None
    rows = []
    for ident, reasons in candidates.items():
        label, status, uri = details[ident]
        content = contents.get(ident, {})
        compatible = uri == class_uri
        if compatible and preferred_n and normalize_label(label) == preferred_n and supplied_date and content.get(date_key) and normalize_label(str(supplied_date)) == normalize_label(str(content[date_key])):
            reasons.add("same_birth_date" if person else "same_foundation_date")
        if not compatible:
            reasons.discard("exact_preferred_label")
            reasons.discard("preferred_matches_variant")
            reasons.discard("variant_matches_preferred")
            reasons.discard("exact_variant_label")
            reasons.discard("similar_preferred_label")
            reasons.discard("similar_variant_label")
        level = "conflict" if "exact_global_identifier" in reasons else "high" if ("exact_preferred_label" in reasons and ("same_birth_date" in reasons or "same_foundation_date" in reasons)) else "possible"
        if reasons:
            rows.append((level, similarities.get(ident, 1.0 if any(x.startswith("exact_") for x in reasons) else 0.0), normalize_label(label), ident, label, status, uri, reasons))
    rows.sort(key=lambda x: ({"conflict": 0, "high": 1, "possible": 2}[x[0]], -x[1], x[2], str(x[3])))
    has_more = len(rows) > limit
    selected = rows[:limit]
    items = [AgentMatchItem(id=ident, preferred_label=label, class_uri=uri, status=status, level=level, blocking=level == "conflict", reasons=[AgentMatchReason(code=code, message=MESSAGES[code]) for code in sorted(reasons)]) for level, _score, _name, ident, label, status, uri, reasons in selected]
    return AgentMatchResult(items=items, has_conflicts=any(x[0] == "conflict" for x in rows), has_matches=bool(rows), has_more=has_more)
