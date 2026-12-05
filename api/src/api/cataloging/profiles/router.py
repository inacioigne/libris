from fastapi import APIRouter, Depends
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
