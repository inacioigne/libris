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
    
class Template(BaseModel):
    id: str
    name: str
    version: str
    resource_class: str
    ontology: str
    status: str
    profile_id: str
    profile_version: str
    sections: list
    
class Profile(BaseModel):
    schema_version: int
    id: str
    version: str
    label: str
    entity_type: EntityType
    class_uri: str
    status: str
    namespaces: dict[str, str]
    fields: dict[str, dict]