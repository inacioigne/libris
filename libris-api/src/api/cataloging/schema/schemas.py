from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field
from api.cataloging.schema.entities import EntityType


class ProfileSummary(BaseModel):
    id: str
    entity_type: EntityType
    label: str
    recommended_version: str


class ProfileList(BaseModel):
    items: list[ProfileSummary]
    
class TemplateValidation(BaseModel):
    model_config = ConfigDict(extra="allow")

    min_length: int | None = None
    max_length: int | None = None


class TemplateLayout(BaseModel):
    model_config = ConfigDict(extra="allow")

    columns: int | None = None


class TemplateProfile(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    version: str


class TemplateField(BaseModel):
    """A template field; group fields may recursively contain child fields."""

    model_config = ConfigDict(extra="allow")

    id: str | None = None
    bind: str | None = None
    property: str | None = None
    label: str
    type: str | None = None
    component: str
    required: bool | None = None
    multiple: bool | None = None
    initialRows: int | None = Field(default=None, ge=0, strict=True)
    validation: TemplateValidation | None = None
    layout: TemplateLayout | None = None
    fields: list[TemplateField] | None = None


class TemplateSection(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    label: str
    order: int
    fields: list[TemplateField]


class Template(BaseModel):
    model_config = ConfigDict(extra="allow")

    id: str
    version: str
    name: str | None = None
    label: str | None = None
    entity_type: EntityType | None = None
    resource_class: str | None = None
    ontology: str | None = None
    status: str | None = None
    profile_id: str | None = None
    profile_version: str | None = None
    profile: TemplateProfile | None = None
    schema_version: int | None = None
    description: str | None = None
    locale: str | None = None
    sections: list[TemplateSection]
    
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
