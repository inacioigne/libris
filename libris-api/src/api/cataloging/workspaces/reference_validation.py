"""Validação referencial guiada exclusivamente pelos metadados do profile."""
from collections import defaultdict
from collections.abc import Mapping
from typing import Any
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.cataloging.authorities.models import Agent, Authority
from api.cataloging.vocabularies.models import (
    Vocabulary, VocabularyVersion, VocabularyVersionConcept,
)
from api.cataloging.workspaces.schemas import ValidationIssue


VOCABULARY_DEFAULT_VERSION = "1.0.0"


def _pointer(base: str, part: str | int) -> str:
    return base + "/" + str(part).replace("~", "~0").replace("/", "~1")


def _collect(fields: Mapping[str, Any], content: Mapping[str, Any], path: str, refs: list) -> None:
    for key, definition in fields.items():
        if not isinstance(definition, Mapping):
            continue
        value = content.get(key)
        if value is None:
            continue
        values = value if isinstance(value, list) else [value]
        for index, item in enumerate(values):
            item_path = _pointer(_pointer(path, key), index) if isinstance(value, list) else _pointer(path, key)
            if item is None or (isinstance(item, str) and not item.strip()):
                continue
            if definition.get("value_type") == "resource" and isinstance(item, Mapping):
                _collect(definition.get("fields", {}), item, item_path, refs)
            elif definition.get("value_type") == "reference" and isinstance(item, str):
                lookup = definition.get("lookup")
                if isinstance(lookup, Mapping) and lookup.get("kind") in {"authority", "vocabulary"} and isinstance(lookup.get("id"), str):
                    refs.append((lookup, item, item_path))


def validate_references(session: Session, definition: Mapping[str, Any], content: Mapping[str, Any], *, base_path: str = "") -> tuple[list[ValidationIssue], list[ValidationIssue]]:
    """Resolve referências únicas em lote e associa o resultado aos seus caminhos."""
    refs: list[tuple[Mapping[str, Any], str, str]] = []
    _collect(definition.get("fields", {}), content, base_path, refs)
    errors: list[ValidationIssue] = []
    warnings: list[ValidationIssue] = []

    authority_refs: dict[UUID, list[tuple[Mapping[str, Any], str]]] = defaultdict(list)
    for lookup, value, path in refs:
        if lookup["kind"] != "authority":
            continue
        try:
            authority_refs[UUID(value)].append((lookup, path))
        except (ValueError, AttributeError):
            errors.append(ValidationIssue(code="invalid_reference_id", message="Identificador de autoridade inválido.", field=path))
    authorities = {}
    if authority_refs:
        rows = session.execute(select(Authority, Agent).outerjoin(Agent, Agent.authority_id == Authority.id).where(Authority.id.in_(authority_refs))).all()
        authorities = {authority.id: (authority, agent) for authority, agent in rows}
    for authority_id, occurrences in authority_refs.items():
        pair = authorities.get(authority_id)
        for lookup, path in occurrences:
            if pair is None:
                errors.append(ValidationIssue(code="authority_not_found", message="Autoridade não encontrada.", field=path))
                continue
            authority, agent = pair
            if authority.type != lookup["id"] or (lookup["id"] == "agent" and agent is None):
                errors.append(ValidationIssue(code="authority_type_mismatch", message="Autoridade incompatível com o tipo esperado.", field=path))
            elif authority.status != "active":
                errors.append(ValidationIssue(code="authority_inactive", message="Autoridade inativa não pode ser utilizada.", field=path))
            else:
                allowed = lookup.get("class_uris", lookup.get("class_uri"))
                allowed = [allowed] if isinstance(allowed, str) else allowed
                if allowed and agent.class_uri not in allowed:
                    errors.append(ValidationIssue(code="authority_class_mismatch", message="Classe da autoridade incompatível com o profile.", field=path))

    vocab_groups: dict[tuple[str, str], dict[str, list[str]]] = defaultdict(lambda: defaultdict(list))
    for lookup, value, path in refs:
        if lookup["kind"] == "vocabulary":
            version = lookup.get("version", VOCABULARY_DEFAULT_VERSION)
            if isinstance(version, str) and version:
                vocab_groups[(lookup["id"], version)][value].append(path)
            else:
                errors.append(ValidationIssue(code="vocabulary_version_unavailable", message="Versão do vocabulário não configurada.", field=path))
    for (vocab_id, version), uri_paths in vocab_groups.items():
        vocabulary = session.get(Vocabulary, vocab_id)
        version_exists = session.scalar(select(VocabularyVersion.version).where(
            VocabularyVersion.vocabulary_id == vocab_id, VocabularyVersion.version == version))
        if vocabulary is None or version_exists is None:
            code = "vocabulary_not_found" if vocabulary is None else "vocabulary_version_unavailable"
            message = "Vocabulário não encontrado." if vocabulary is None else "Versão do vocabulário indisponível."
            for paths in uri_paths.values():
                for path in paths:
                    errors.append(ValidationIssue(code=code, message=message, field=path))
            continue
        scheme_constraints = {lookup.get("scheme_uri") for lookup, _, _ in refs
                              if lookup["kind"] == "vocabulary" and lookup["id"] == vocab_id}
        scheme_constraints.discard(None)
        if scheme_constraints and scheme_constraints != {vocabulary.scheme_uri}:
            for paths in uri_paths.values():
                for path in paths:
                    errors.append(ValidationIssue(code="vocabulary_scheme_mismatch", message="Esquema do vocabulário incompatível com o profile.", field=path))
            continue
        rows = session.execute(select(VocabularyVersionConcept.concept_uri, VocabularyVersionConcept.status).where(
            VocabularyVersionConcept.vocabulary_id == vocab_id,
            VocabularyVersionConcept.version == version,
            VocabularyVersionConcept.concept_uri.in_(uri_paths))).all()
        concepts = {uri: status for uri, status in rows}
        for uri, paths in uri_paths.items():
            for path in paths:
                if uri not in concepts:
                    errors.append(ValidationIssue(code="concept_not_found", message="Conceito não encontrado nesta versão do vocabulário.", field=path))
                elif concepts[uri] == "deprecated":
                    warnings.append(ValidationIssue(code="deprecated_concept", message="O conceito está descontinuado.", field=path))
    return errors, warnings
