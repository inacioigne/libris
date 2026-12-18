"""Orquestração de criação de agente com profile versionado."""
from collections.abc import Mapping
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from api.cataloging.authorities.commands import AuthorityIdentifierInput, AuthorityLabelInput, CreateAgentCommand
from api.cataloging.authorities.exceptions import AuthorityValidationError, ValidationIssue
from api.cataloging.schema.document_validation import prepare_document, validate_document
from api.cataloging.schema.import_profile import validate_definition
from api.cataloging.schema.models import CatalogingProfile, CatalogingProfileVersion
from api.cataloging.authorities.validation import _valid_uri


class ProfileResolutionError(Exception):
    def __init__(self, code: str, field: str):
        self.code, self.field = code, field


def resolve_agent_profile(session: Session, profile_id: str, version: str) -> tuple[CatalogingProfile, dict[str, Any]]:
    row = session.execute(select(CatalogingProfile, CatalogingProfileVersion).join(
        CatalogingProfileVersion, CatalogingProfileVersion.profile_id == CatalogingProfile.id
    ).where(CatalogingProfile.id == profile_id, CatalogingProfileVersion.version == version)).one_or_none()
    if row is None:
        profile = session.get(CatalogingProfile, profile_id)
        raise ProfileResolutionError("profile_version_not_found" if profile else "profile_not_found", "/profile_version" if profile else "/profile_id")
    profile, version_row = row
    try:
        definition = validate_definition(version_row.definition)
        if (definition["id"] != profile_id or definition["version"] != version or
                definition["entity_type"] != profile.entity_type or profile.entity_type != "agent" or
                definition.get("status") != "published" or not isinstance(definition.get("class_uri"), str) or
                not _valid_uri(definition["class_uri"]) or definition.get("schema_version") not in {1, 2}):
            if profile.entity_type != "agent" or definition.get("entity_type") != "agent":
                raise ProfileResolutionError("invalid_profile_entity_type", "/profile_id")
            if definition.get("status") != "published":
                raise ProfileResolutionError("profile_not_published", "/profile_version")
            raise ValueError("Profile metadata mismatch")
    except ProfileResolutionError:
        raise
    except (ValueError, TypeError, KeyError):
        raise RuntimeError("Persisted cataloging profile is invalid") from None
    return profile, definition


def build_agent_command(profile: Mapping[str, Any], raw_document: Mapping[str, Any]) -> CreateAgentCommand:
    document = dict(raw_document)
    for key in ("content", "labels", "identifiers", "sort_label"):
        document.setdefault(key, {} if key == "content" else ([] if key in {"labels", "identifiers"} else None))
    # Structural validation runs before optional-value preparation so unknown
    # and protected keys cannot disappear silently.
    issues = validate_document(profile, document)
    prepared = prepare_document(document, profile)
    if issues:
        raise AuthorityValidationError(issues)
    supported = {"preferred_label", "sort_label", "content", "labels", "identifiers"}
    unsupported = set(profile["fields"]) - supported
    if unsupported:
        raise AuthorityValidationError([ValidationIssue("unsupported_profile_field", "/profile_version", "O profile contém campos incompatíveis com o modelo de autoridade.")])
    return CreateAgentCommand(
        preferred_label=prepared["preferred_label"], class_uri=profile["class_uri"],
        sort_label=prepared.get("sort_label"), content=prepared.get("content", {}),
        labels=tuple(AuthorityLabelInput(label=item["label"], label_type=item["label_type"], language=item.get("language")) for item in prepared.get("labels", [])),
        identifiers=tuple(AuthorityIdentifierInput(scheme=item["scheme"], value=item["value"], uri=item.get("uri")) for item in prepared.get("identifiers", [])),
    )


def build_agent_update_command(profile: Mapping[str, Any], raw_document: Mapping[str, Any]):
    """Prepara substituição integral sem aplicar defaults às propriedades ausentes."""
    from api.cataloging.authorities.commands import UpdateAgentCommand

    required = {"preferred_label", "sort_label", "content", "labels", "identifiers"}
    missing = required - raw_document.keys()
    if missing:
        raise AuthorityValidationError([ValidationIssue("required", "/data/" + name, "Campo obrigatório.") for name in sorted(missing)])
    issues = validate_document(profile, raw_document)
    supported = {"preferred_label", "sort_label", "content", "labels", "identifiers"}
    if set(profile["fields"]) - supported:
        issues.append(ValidationIssue("unsupported_profile_field", "/profile_version", "O profile contém campos incompatíveis com o modelo de autoridade."))
    if issues:
        raise AuthorityValidationError(issues)
    prepared = prepare_document(raw_document, profile)
    return UpdateAgentCommand(
        preferred_label=prepared["preferred_label"], class_uri=profile["class_uri"],
        sort_label=prepared["sort_label"], content=prepared["content"],
        labels=tuple(AuthorityLabelInput(label=x["label"], label_type=x["label_type"], language=x.get("language")) for x in prepared["labels"]),
        identifiers=tuple(AuthorityIdentifierInput(scheme=x["scheme"], value=x["value"], uri=x.get("uri")) for x in prepared["identifiers"]),
    )
