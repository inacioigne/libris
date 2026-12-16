from os import environ
from pathlib import Path

# from api.cataloging.templates.schemas import Template
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.cataloging.schema.models import CatalogingProfile, CatalogingProfileVersion
from api.cataloging.schema.schemas import EntityType, ProfileList, ProfileSummary, Template, Profile
from api.cataloging.schema.compatibility import (
    TemplateProfileCompatibilityError,
    template_has_binds,
    validate_template_profile_compatibility,
)
from api.database import get_session

router = APIRouter(prefix="/schema", tags=["cataloging schemas"])


# @router.get("", response_model=ProfileList)
# def list_profiles(entity_type: EntityType | None = None, session: Session = Depends(get_session)) -> ProfileList:
#     statement = (
#         select(CatalogingProfile.id, CatalogingProfile.entity_type,
#                CatalogingProfileVersion.definition["label"].as_string().label("label"),
#                CatalogingProfile.recommended_version)
#         .join(CatalogingProfileVersion,
#               (CatalogingProfile.id == CatalogingProfileVersion.profile_id)
#               & (CatalogingProfile.recommended_version == CatalogingProfileVersion.version))
#         .order_by(CatalogingProfile.entity_type, CatalogingProfile.id)
#     )
#     if entity_type is not None:
#         statement = statement.where(CatalogingProfile.entity_type == entity_type)
#     return ProfileList(items=[ProfileSummary.model_validate(row._mapping) for row in session.execute(statement)])


# @router.get("/{profile_id}/versions/{version}", response_model=dict[str, Any],
#             responses={404: {"description": "Perfil ou versão não encontrado"}})
# def get_profile_version(profile_id: str, version: str, session: Session = Depends(get_session)) -> dict[str, Any]:
#     profile_version = session.get(CatalogingProfileVersion, (profile_id, version))
#     if profile_version is None:
#         raise HTTPException(status_code=404, detail="Perfil ou versão não encontrado")
#     return profile_version.definition

CATALOGING_DIR = Path(environ.get("LIBRIS_CATALOGING_DIR", Path(__file__).resolve().parents[4] / "cataloging_profiles" / "work"))
PROFILES_DIR = CATALOGING_DIR / "profiles"
TEMPLATES_DIR = Path(environ.get("LIBRIS_TEMPLATES_DIR", CATALOGING_DIR / "templates"))


def _versioned_definition(directory: Path, identifier: str) -> Path | None:
    versions = [path for path in (directory / identifier).glob("*.json") if path.is_file()]
    if not versions:
        return None
    # Version filenames use semver; numeric components avoid lexicographic ordering (1.10 > 1.9).
    def version_key(path: Path) -> tuple[int, ...]:
        try:
            return tuple(int(part) for part in path.stem.split("."))
        except ValueError:
            return (0,)
    return max(versions, key=version_key)

@router.get(
    "/profiles/{profile_name}", 
    responses={404: {"description": "Profile not found"}})
def get_profile(profile_name: str):
    profile_id = profile_name.lower()
    profile_path = _versioned_definition(PROFILES_DIR, profile_id)
    if profile_path is None:
        raise HTTPException(status_code=404, detail="profile_not_found")
    definition = profile_path.read_text(encoding="utf-8")
    return Profile.model_validate_json(definition)

@router.get("/templates", response_model=list[str])
def list_templates() -> list[str]:
    return sorted(path.name for path in TEMPLATES_DIR.iterdir() if path.is_dir() and _versioned_definition(TEMPLATES_DIR, path.name))


@router.get(
    "/templates/{template_name}", 
    responses={404: {"description": "Template não encontrado"}})
def get_template(template_name: str) -> Template:
    template_id = template_name.lower()
    if template_id not in list_templates():
        raise HTTPException(status_code=404, detail="template_not_found")
    template_path = _versioned_definition(TEMPLATES_DIR, template_id)
    if template_path is None:
        raise HTTPException(status_code=404, detail="template_not_found")
    definition = template_path.read_text(encoding="utf-8")
    template = Template.model_validate_json(definition)

    if template_has_binds(template):
        profile_ref = template.profile
        if profile_ref and (
            (template.profile_id is not None and template.profile_id != profile_ref.id)
            or (template.profile_version is not None and template.profile_version != profile_ref.version)
        ):
            raise HTTPException(status_code=500, detail="template_profile_reference_mismatch")
        profile_id = profile_ref.id if profile_ref else template.profile_id
        profile_version = profile_ref.version if profile_ref else template.profile_version
        if not profile_id or not profile_version:
            raise HTTPException(status_code=500, detail="template_profile_reference_missing")
        if any(part in {".", ".."} or "/" in part or "\\" in part for part in (profile_id, profile_version)):
            raise HTTPException(status_code=500, detail="template_profile_reference_invalid")

        profile_path = PROFILES_DIR / profile_id / f"{profile_version}.json"
        if not profile_path.is_file():
            raise HTTPException(status_code=500, detail="template_profile_not_found")

        profile = Profile.model_validate_json(profile_path.read_text(encoding="utf-8"))
        if (profile.id, profile.version) != (profile_id, profile_version):
            raise HTTPException(status_code=500, detail="template_profile_version_mismatch")
        try:
            validate_template_profile_compatibility(template, profile)
        except TemplateProfileCompatibilityError as error:
            raise HTTPException(status_code=500, detail=f"template_profile_incompatible: {error}") from error

    return template
