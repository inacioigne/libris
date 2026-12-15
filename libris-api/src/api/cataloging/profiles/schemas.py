from typing import Literal

from pydantic import BaseModel

EntityType = Literal["work", "instance", "item"]


class ProfileSummary(BaseModel):
    id: str
    entity_type: EntityType
    label: str
    recommended_version: str


class ProfileList(BaseModel):
    items: list[ProfileSummary]
