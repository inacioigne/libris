# from profile import Profile
from typing import Any
from os import environ, listdir
from pathlib import Path

# from api.cataloging.templates.schemas import Template
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.cataloging.schema.models import CatalogingProfile, CatalogingProfileVersion
from api.cataloging.schema.schemas import EntityType, ProfileList, ProfileSummary, Template, Profile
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

TEMPLATES_DIR = Path(environ.get("LIBRIS_TEMPLATES_DIR", Path(__file__).resolve().parents[4] / "cataloging_profiles" / "work" / "templates"))

@router.get(
    "/profiles/{profile_name}", 
    responses={404: {"description": "Profile not found"}})
def get_profile(profile_name: str):
    profile_id = profile_name.lower()
    PROFILE_PATH = Path(f"/app/cataloging_profiles/work/{profile_id}.json")
    try:
        definition = PROFILE_PATH.read_text(encoding="utf-8")
        
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="profile_not_found")
    return Profile.model_validate_json(definition)

@router.get("/templates", response_model=list[str])
def list_templates() -> list[str]:
    return sorted(path.stem for path in TEMPLATES_DIR.glob("*.json") if path.is_file())


@router.get(
    "/templates/{template_name}", 
    responses={404: {"description": "Template não encontrado"}})
def get_template(template_name: str) -> Template:
    template_id = template_name.lower()
    print(f"[DEBUG] {TEMPLATES_DIR} / {template_id}")    
    if template_id not in list_templates():
        
        raise HTTPException(status_code=404, detail="template_not_found")
    try:
        definition = (TEMPLATES_DIR / f"{template_id}.json").read_text(encoding="utf-8")
        
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail="template_not_found")
    return Template.model_validate_json(definition)