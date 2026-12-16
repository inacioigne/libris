from typing import Any

from fastapi import APIRouter, HTTPException, Query

from api.cataloging.schema.compatibility import (
    TemplateProfileCompatibilityError,
    template_has_binds,
    validate_template_profile_compatibility,
)
from api.cataloging.schema.files import DefinitionNotFound, list_definitions, load_definition
from api.cataloging.schema.schemas import EntityType, ProfileList, ProfileSummary, Template

router = APIRouter(prefix="/schema", tags=["cataloging schemas"])


def _load(kind: str, identifier: str, version: str | None = None) -> dict[str, Any]:
    try:
        return load_definition(kind, identifier, version)
    except DefinitionNotFound:
        noun = "Perfil" if kind == "profiles" else "Template"
        raise HTTPException(status_code=404, detail=f"{noun} ou versão não encontrado") from None


def _validated_template(identifier: str, version: str | None = None) -> dict[str, Any]:
    definition = _load("templates", identifier, version)
    template = Template.model_validate(definition)
    if template_has_binds(template):
        profile_id = template.profile.id if template.profile else template.profile_id
        profile_version = template.profile.version if template.profile else template.profile_version
        if template.profile and ((template.profile_id and template.profile_id != profile_id) or
                                 (template.profile_version and template.profile_version != profile_version)):
            raise HTTPException(status_code=500, detail="template_profile_reference_mismatch")
        if not profile_id or not profile_version:
            raise HTTPException(status_code=500, detail="template_profile_reference_missing")
        try:
            profile = load_definition("profiles", profile_id, profile_version)
            validate_template_profile_compatibility(template, profile)
        except DefinitionNotFound:
            raise HTTPException(status_code=500, detail="template_profile_not_found") from None
        except TemplateProfileCompatibilityError as error:
            raise HTTPException(status_code=500, detail=f"template_profile_incompatible: {error}") from error
    return definition


@router.get("/profiles", response_model=ProfileList)
def list_profiles(entity_type: EntityType | None = Query(default=None)) -> ProfileList:
    items = []
    for definition in list_definitions("profiles"):
        if entity_type is not None and definition.get("entity_type") != entity_type:
            continue
        items.append(ProfileSummary(id=definition["id"], entity_type=definition["entity_type"],
                                    label=definition["label"], recommended_version=definition["version"]))
    return ProfileList(items=items)


@router.get("/profiles/{profile_id}", response_model=dict[str, Any], responses={404: {"description": "Perfil não encontrado"}})
def get_profile(profile_id: str) -> dict[str, Any]:
    return _load("profiles", profile_id)


@router.get("/profiles/{profile_id}/versions/{version}", response_model=dict[str, Any], responses={404: {"description": "Perfil ou versão não encontrado"}})
def get_profile_version(profile_id: str, version: str) -> dict[str, Any]:
    return _load("profiles", profile_id, version)


@router.get("/templates", response_model=list[dict[str, Any]])
def list_templates(entity_type: EntityType | None = Query(default=None)) -> list[dict[str, Any]]:
    return [definition for definition in list_definitions("templates")
            if entity_type is None or definition.get("entity_type") == entity_type]


@router.get("/templates/{template_id}", response_model=dict[str, Any], responses={404: {"description": "Template não encontrado"}})
def get_template(template_id: str) -> dict[str, Any]:
    return _validated_template(template_id)


@router.get("/templates/{template_id}/versions/{version}", response_model=dict[str, Any], responses={404: {"description": "Template ou versão não encontrado"}})
def get_template_version(template_id: str, version: str) -> dict[str, Any]:
    return _validated_template(template_id, version)
