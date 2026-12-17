"""Operações de resolução e validação compartilhadas pelo schema."""
from typing import Any

from api.cataloging.schema.compatibility import (
    TemplateProfileCompatibilityError,
    template_has_binds,
    validate_template_profile_compatibility,
)
from api.cataloging.schema.entities import EntityType
from api.cataloging.schema.files import (
    DefinitionNotFound,
    InvalidDefinitionError,
    list_definitions,
    load_definition,
)
from api.cataloging.schema.schemas import Profile, Template


class SchemaConfigurationError(InvalidDefinitionError):
    """A stored template has an invalid or incompatible profile reference."""


def get_profile(identifier: str, version: str | None = None) -> dict[str, Any]:
    return load_definition("profiles", identifier, version)


def list_profiles(entity_type: EntityType | None = None) -> list[dict[str, Any]]:
    return list_definitions("profiles", entity_type=entity_type)


def resolve_template_profile(template: Template) -> dict[str, Any] | None:
    referenced = bool(template.profile or template.profile_id or template.profile_version or template_has_binds(template))
    if not referenced:
        return None
    profile_id = template.profile.id if template.profile else template.profile_id
    profile_version = template.profile.version if template.profile else template.profile_version
    if not profile_id or not profile_version:
        raise SchemaConfigurationError("template_profile_reference_missing")
    try:
        profile = load_definition("profiles", profile_id, profile_version, entity_type=template.entity_type)
    except DefinitionNotFound as exc:
        raise SchemaConfigurationError("template_profile_not_found") from exc
    try:
        validate_template_profile_compatibility(template, profile)
    except TemplateProfileCompatibilityError as exc:
        raise SchemaConfigurationError(f"template_profile_incompatible: {exc}") from exc
    return profile


def validate_template(definition: dict[str, Any]) -> dict[str, Any]:
    try:
        template = Template.model_validate(definition)
    except Exception as exc:
        raise SchemaConfigurationError("schema_definition_invalid") from exc
    resolve_template_profile(template)
    return definition


def get_template(identifier: str, version: str | None = None) -> dict[str, Any]:
    return validate_template(load_definition("templates", identifier, version))


def list_templates(entity_type: EntityType | None = None) -> list[dict[str, Any]]:
    return [validate_template(item) for item in list_definitions("templates", entity_type=entity_type)]


def validate_profile_definition(definition: dict[str, Any]) -> Profile:
    return Profile.model_validate(definition)
