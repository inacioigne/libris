from typing import Any

from fastapi import APIRouter, HTTPException, Query

from api.cataloging.schema.entities import EntityType
from api.cataloging.schema.files import DefinitionNotFound, InvalidDefinitionError
from api.cataloging.schema.schemas import Profile, ProfileList, ProfileSummary
from api.cataloging.schema.service import (
    SchemaConfigurationError,
    get_profile as service_get_profile,
    get_template as service_get_template,
    list_profiles as service_list_profiles,
    list_templates as service_list_templates,
)

router = APIRouter(prefix="/schema", tags=["cataloging schemas"])


def _load(kind: str, identifier: str, version: str | None = None) -> dict[str, Any]:
    try:
        return service_get_profile(identifier, version) if kind == "profiles" else service_get_template(identifier, version)
    except DefinitionNotFound:
        noun = "Perfil" if kind == "profiles" else "Template"
        raise HTTPException(status_code=404, detail=f"{noun} ou versão não encontrado") from None
    except (InvalidDefinitionError, SchemaConfigurationError):
        raise HTTPException(status_code=500, detail="schema_definition_invalid") from None


@router.get("/profiles", response_model=ProfileList)
def list_profiles(entity_type: EntityType | None = Query(default=None)) -> ProfileList:
    items = []
    try:
        definitions = service_list_profiles(entity_type)
    except InvalidDefinitionError:
        raise HTTPException(status_code=500, detail="schema_definition_invalid") from None
    for definition in definitions:
        items.append(ProfileSummary(id=definition["id"], entity_type=definition["entity_type"],
                                    label=definition["label"], recommended_version=definition["version"]))
    return ProfileList(items=items)


@router.get("/profiles/{profile_id}", response_model=Profile, responses={404: {"description": "Perfil não encontrado"}})
def get_profile(profile_id: str) -> dict[str, Any]:
    return _load("profiles", profile_id)


@router.get("/profiles/{profile_id}/versions/{version}", response_model=Profile, responses={404: {"description": "Perfil ou versão não encontrado"}})
def get_profile_version(profile_id: str, version: str) -> dict[str, Any]:
    return _load("profiles", profile_id, version)


@router.get("/templates", response_model=list[dict[str, Any]])
def list_templates(entity_type: EntityType | None = Query(default=None)) -> list[dict[str, Any]]:
    try:
        definitions = service_list_templates(entity_type)
    except (InvalidDefinitionError, SchemaConfigurationError):
        raise HTTPException(status_code=500, detail="schema_definition_invalid") from None
    return definitions


@router.get("/templates/{template_id}", response_model=dict[str, Any], responses={404: {"description": "Template não encontrado"}})
def get_template(template_id: str) -> dict[str, Any]:
    return _load("templates", template_id)


@router.get("/templates/{template_id}/versions/{version}", response_model=dict[str, Any], responses={404: {"description": "Template ou versão não encontrado"}})
def get_template_version(template_id: str, version: str) -> dict[str, Any]:
    return _load("templates", template_id, version)
