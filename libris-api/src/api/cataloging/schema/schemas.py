from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict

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
    
class ProfileConstraints(BaseModel):
    model_config = ConfigDict(extra="allow")

    min_length: int | None = None
    max_length: int | None = None
    non_blank: bool | None = None


class ProfileLookup(BaseModel):
    model_config = ConfigDict(extra="allow")

    kind: str
    id: str
    scheme_uri: str | None = None


class ProfileField(BaseModel):
    """A profile field; resource fields may recursively define child fields."""

    model_config = ConfigDict(extra="allow")

    label: str
    property_uri: str
    class_uri: str | None = None
    value_type: Literal["literal", "resource", "reference"]
    datatype: str | None = None
    min_occurs_on_publish: int | None = None
    max_occurs: int | None = None
    lookup: ProfileLookup | None = None
    constraints: ProfileConstraints | None = None
    fields: dict[str, ProfileField] | None = None


class Profile(BaseModel):
    schema_version: int
    id: str
    version: str
    label: str
    entity_type: EntityType
    class_uri: str
    status: str
    namespaces: dict[str, str]
    fields: dict[str, ProfileField]
