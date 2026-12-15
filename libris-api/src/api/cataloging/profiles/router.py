from typing import Any

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from api.cataloging.profiles.models import CatalogingProfile, CatalogingProfileVersion
from api.cataloging.profiles.schemas import EntityType, ProfileList, ProfileSummary
from api.database import get_session

router = APIRouter(prefix="/cataloging-profiles", tags=["cataloging profiles"])


@router.get("", response_model=ProfileList)
def list_profiles(entity_type: EntityType | None = None, session: Session = Depends(get_session)) -> ProfileList:
    statement = (
        select(CatalogingProfile.id, CatalogingProfile.entity_type,
               CatalogingProfileVersion.definition["label"].as_string().label("label"),
               CatalogingProfile.recommended_version)
        .join(CatalogingProfileVersion,
              (CatalogingProfile.id == CatalogingProfileVersion.profile_id)
              & (CatalogingProfile.recommended_version == CatalogingProfileVersion.version))
        .order_by(CatalogingProfile.entity_type, CatalogingProfile.id)
    )
    if entity_type is not None:
        statement = statement.where(CatalogingProfile.entity_type == entity_type)
    return ProfileList(items=[ProfileSummary.model_validate(row._mapping) for row in session.execute(statement)])


@router.get("/{profile_id}/versions/{version}", response_model=dict[str, Any],
            responses={404: {"description": "Perfil ou versão não encontrado"}})
def get_profile_version(profile_id: str, version: str, session: Session = Depends(get_session)) -> dict[str, Any]:
    profile_version = session.get(CatalogingProfileVersion, (profile_id, version))
    if profile_version is None:
        raise HTTPException(status_code=404, detail="Perfil ou versão não encontrado")
    return profile_version.definition
